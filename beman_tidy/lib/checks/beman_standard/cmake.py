#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

from abc import ABC
from collections.abc import Iterable

import re

import cmake_parser
from cmake_parser.ast import (
    AstNode,
    Block,
    Command,
    ForEach,
    Function,
    If,
    Macro,
    Option,
    While,
)

from beman_tidy.lib.utils.cmake import (
    cmake_build_skip_subdir_option_pattern,
    cmake_has_unguarded_subdirectory,
)

from ..system.registry import register_beman_standard_check
from ..base.file_base_check import FileBaseCheck

# [cmake.*] checks category.
# All checks in this file extend the CMakeBaseCheck class.
#
# Note: CMakeBaseCheck is not a registered check!
class CMakeBaseCheck(FileBaseCheck, ABC):
    """
    Represents a base class for checks related to CMake files.

    CMakeBaseCheck is designed to validate and analyze CMakeLists.txt
    files in the context of a repository. It provides functionality
    to parse CMake files and extract specific data.

    Methods:
    -------
    - parse_raw and parse_tree (Core functionality for parsing CMake code):
    parse_raw:
        - Returns a simplified AST containing Command and Comment nodes
        - (Command - Generic representation of a single CMake instruction; Comment - CMake comment)
        - Hierarchical structures such as if() or function() blocks are not resolved

    parse_tree:
        - Returns a fully constructed AST.
        - Resolves block structures such as function(), if(), include() and more.
        - The block structures return specialized AST nodes (e.g., Function, If, Include, etc.).

    See more here: https://roehling.github.io/cmake_parser/api/parser.html

    Attributes:
        repo_info: Contains information about the repository being checked.
        beman_standard_check_config: Configuration settings for the Beman standard checks.
    """
    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config, "CMakeLists.txt")

    def get_cmake_parse_raw(self, skip_comments=True) -> Iterable[AstNode]:
        return cmake_parser.parser.parse_raw(self.read(), skip_comments=skip_comments)

    def get_cmake_parse_tree(self, skip_comments=True) -> Iterable[AstNode]:
        return cmake_parser.parser.parse_tree(self.read(), skip_comments=skip_comments)

    @staticmethod
    def get_cmake_library_name(ast):
        cmake_library_name = None

        for item in ast:
            if not isinstance(item, Command):
                continue

            if item.identifier == "add_library":
                if item.args:
                    cmake_library_name = item.args[0].value
                    break

        return cmake_library_name

    @staticmethod
    def get_cmake_project_name(ast):
        cmake_project_name = None

        for item in ast:
            if not isinstance(item, Command):
                continue

            if item.identifier == "project":
                if item.args:
                    cmake_project_name = item.args[0].value
                    break

        return cmake_project_name

    def get_cmake_library_alias(self):
        ast = self.get_cmake_parse_raw()
        cmake_library_alias = None

        for item in ast:
            if item.identifier == "add_library":
                args = [arg.value for arg in item.args]

                # Check that there are 3 args [library_alias, 'ALIAS', library_name]
                if len(args) != 3:
                    continue

                # Check that the 2nd arg is 'ALIAS'
                if args[1].upper() != "ALIAS":
                    continue

                # Ensure the alias's final component matches the library target's final component.
                # E.g., "beman::foo" -> "foo"
                alias_last = args[0].split("::")[-1]
                target_last = args[2].split(".")[-1]
                if alias_last != target_last:
                    continue

                # If the alias matches the expected alias, return it.
                if args[0] == self.library_alias:
                    cmake_library_alias = args[0]
                    break

        return cmake_library_alias

    def get_cmake_target_names(self):
        ast = self.get_cmake_parse_raw()
        cmake_target_names = []

        for item in ast:
            if item.identifier == "add_library" or item.identifier == "add_executable":
                if item.args:
                    cmake_target_names.append(item.args[0].value)

        return cmake_target_names


@register_beman_standard_check("cmake.default")
class CMakeDefaultCheck(CMakeBaseCheck):
    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config)

    def _is_library_add_library_command(self, command):
        if command.identifier != "add_library":
            return False
        if not command.args:
            return False
        if command.args[0].value != self.library_name:
            return False
        if len(command.args) >= 2 and command.args[1].value.upper() == "ALIAS":
            return False
        return True

    def _has_unconditional_library_target(self, ast_tree):
        for item in ast_tree:
            if isinstance(item, Command) and self._is_library_add_library_command(item):
                return True
        return False

    def _get_option_defaults(self, ast_tree):
        options = {}
        for item in ast_tree:
            if isinstance(item, Option) and item.args:
                args = [arg.value for arg in item.args]
                if args:
                    options[args[0]] = args[2] if len(args) >= 3 else None
        return options

    def _library_if_conditions(self, ast_tree):
        conditions = []
        for item in ast_tree:
            if isinstance(item, If) and item.args:
                condition = item.args[0].value
                for sub in item.if_true or []:
                    if isinstance(sub, Command) and self._is_library_add_library_command(sub):
                        conditions.append(condition)
        return conditions

    def check(self):
        ast_raw = list(self.get_cmake_parse_raw())
        ast_tree = list(self.get_cmake_parse_tree())
        has_library_in_raw = any(
            self._is_library_add_library_command(item)
            for item in ast_raw
            if isinstance(item, Command)
        )

        if not has_library_in_raw:
            self.log("CMake library target is not built by default. "
                     f"Expected unconditional add_library('{self.library_name}') in the root CMakeLists.txt. "
                     "Please update the CMakeLists.txt file according to the Beman Standard. "
                     "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakedefault for more information.")
            return False

        if self._has_unconditional_library_target(ast_tree):
            return True

        option_defaults = self._get_option_defaults(ast_tree)
        if_conditions = self._library_if_conditions(ast_tree)

        for condition in if_conditions:
            if condition in option_defaults and (option_defaults[condition] or "").upper() == "OFF":
                self.log("CMake library target is guarded by an option defaulting to OFF. "
                         f"The library target '{self.library_name}' must be built unconditionally. "
                         "Please update the CMakeLists.txt file according to the Beman Standard. "
                         "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakedefault for more information.")
                return False

        self.log("CMake library target is only built conditionally. "
                 f"Expected unconditional add_library('{self.library_name}') in the root CMakeLists.txt. "
                 "Please update the CMakeLists.txt file according to the Beman Standard. "
                 "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakedefault for more information.")
        return False

    def fix(self):
        self.log(
            "Please update the root CMakeLists.txt so that the main library target is built unconditionally by default. "
            "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakedefault for more information."
        )
        return False


# TODO cmake.use_find_package


@register_beman_standard_check("cmake.project_name")
class CMakeProjectNameCheck(CMakeBaseCheck):
    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config)

    def check(self):
        ast = self.get_cmake_parse_raw()
        cmake_project_name = self.get_cmake_project_name(ast)

        if cmake_project_name is None:
            self.log("CMake project name not found. "
                     f"Expected project name: '{self.library_name}'. "
                     "Please update the CMakeLists.txt file according to the Beman Standard. "
                     "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakeproject_name for more information.")
            return False

        if cmake_project_name != self.library_name:
            self.log(f"Invalid CMake project name - got: '{cmake_project_name}', expected: '{self.library_name}'. "
                     "Please update the CMakeLists.txt file according to the Beman Standard. "
                     "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakeproject_name for more information.")
            return False

        return True

    def fix(self):
        self.log(
            "Please update the CMakeLists.txt file so that the CMake project name is identical to the Beman project name. "
            "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakeproject_name for more information."
        )
        return False


# TODO cmake.passive_projects


@register_beman_standard_check("cmake.library_name")
class CMakeLibraryNameCheck(CMakeBaseCheck):
    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config)

    def check(self):
        ast = self.get_cmake_parse_raw()
        cmake_library_name = self.get_cmake_library_name(ast)

        if cmake_library_name is None:
            self.log("CMake library target name not found. "
                     f"Expected library target name: '{self.library_name}'. "
                     "Please update the CMakeLists.txt file according to the Beman Standard. "
                     "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakelibrary_name for more information.")
            return False

        if cmake_library_name != self.library_name:
            self.log(f"Invalid CMake library target name - got: '{cmake_library_name}', expected: '{self.library_name}'. "
                     "Please update the CMakeLists.txt file according to the Beman Standard. "
                     "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakelibrary_name for more information.")
            return False

        return True

    def fix(self):
        self.log(
            "Please update the CMakeLists.txt file so that the CMake library target's name is identical to the Beman library name. "
            "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakelibrary_name for more information."
        )
        return False


@register_beman_standard_check("cmake.library_alias")
class CMakeLibraryAliasCheck(CMakeBaseCheck):
    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config)

    def check(self):
        ast = self.get_cmake_parse_raw()

        expected_library_alias = "beman::" + self.short_name

        for item in ast:
            if not isinstance(item, Command):
                continue

            if item.identifier == "add_library":
                args = [arg.value for arg in item.args]

                # Check that there are 3 args [library_alias, 'ALIAS', library_name]
                if len(args) != 3:
                    continue

                # Check that the 2nd arg is 'ALIAS'
                if args[1] != "ALIAS":
                    continue

                # Check that the 1st argument stripped of the prefix matches the 3rd arg stripped
                if list(filter(None, args[0].split(":"))) != args[2].split("."):
                    continue

                if args[0] == expected_library_alias:
                    return True

        self.log("Missing or invalid CMake library alias target. "
                 f"Expected alias target: '{expected_library_alias}'. "
                 "Please update the CMakeLists.txt file according to the Beman Standard. "
                 "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakelibrary_alias for more information.")
        return False

    def fix(self):
        self.log(
            "Please update the CMakeLists.txt file so that it creates an alias of the library target named 'beman::<short_name>'. "
            "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakelibrary_alias for more information."
        )
        return False


# Note: this check currently parses only the top-level CMakeLists.txt,
# so it will not see targets defined in add_subdirectory() files.
# TODO: extend check to recurse into subdirectories for full coverage
@register_beman_standard_check("cmake.target_names")
class CMakeTargetNamesCheck(CMakeBaseCheck):
    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config)

    def check(self):
        wrong_prefix = False

        cmake_target_names = self.get_cmake_target_names()

        for target_name in cmake_target_names:
            # skip the library name and library alias targets
            if target_name == self.library_name or target_name == self.library_alias:
                continue

            # all other targets must begin with '<library_name>.'
            if not target_name.startswith(f"{self.library_name}."):
                wrong_prefix = True
                self.log(f"Invalid CMake target name - got: '{target_name}', expected prefix: '{self.library_name}.'")

        if wrong_prefix:
            self.log(
                "Please update the CMakeLists.txt file according to the Beman Standard. "
                "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmaketarget_names for more information."
            )

            return False

        return True

    def fix(self):
        self.log(
            "Please update the CMakeLists.txt file so that all targets, aside from the library target, begin with the '<library_name>.' prefix. "
            "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmaketarget_names for more information."
        )
        return False


@register_beman_standard_check("cmake.config")
class CMakeConfigCheck(CMakeBaseCheck):
    """
    [cmake.config]: At install time, a <library_name>-config.cmake must be created
    which exports a beman::<short_name> target.

    Accepted forms in the root CMakeLists.txt:
    - beman_install_library(<library_name> TARGETS ... <library_name> ...) with no
      NAMESPACE other than beman::. The helper exports each beman.<x> target as
      beman::<x>, so <library_name> must be one of the TARGETS.
    - A hand-written config package: install(TARGETS <library_name> ... EXPORT <set>),
      EXPORT_NAME <short_name> on <library_name>, install(EXPORT <set> ... NAMESPACE beman::)
      and install(FILES ... <library_name>-config.cmake ...).

    Commands are evaluated in order, on a best-effort basis: variables from project(),
    set(), unset() and option() are resolved as they are at each command, function and
    macro bodies count only where they are called (with their parameters bound to the
    call arguments), and if() branches and while() bodies are skipped only when the
    condition is a constant (e.g. if(FALSE)). Other conditions are not evaluated, so
    commands in all of their branches count. EXPORT_NAME is checked at its final value.
    """

    _VARIABLE_REFERENCE = re.compile(r"\$\{([A-Za-z0-9_.+-]+)\}")
    _MAX_RESOLVE_DEPTH = 10
    _MAX_CALL_DEPTH = 10
    _BEMAN_NAMESPACE = "beman::"
    _BEMAN_INSTALL_LIBRARY = "beman_install_library"
    _BEMAN_INSTALL_LIBRARY_KEYWORDS = {
        "TARGETS",
        "DEPENDENCIES",
        "NAMESPACE",
        "EXPORT_NAME",
        "DESTINATION",
    }
    # Keywords that end the target list of install(TARGETS ...).
    _INSTALL_TARGETS_KEYWORDS = {
        "EXPORT",
        "RUNTIME_DEPENDENCIES",
        "RUNTIME_DEPENDENCY_SET",
        "ARCHIVE",
        "LIBRARY",
        "RUNTIME",
        "OBJECTS",
        "FRAMEWORK",
        "BUNDLE",
        "PRIVATE_HEADER",
        "PUBLIC_HEADER",
        "RESOURCE",
        "FILE_SET",
        "CXX_MODULES_BMI",
        "INCLUDES",
        "DESTINATION",
        "PERMISSIONS",
        "CONFIGURATIONS",
        "COMPONENT",
        "NAMELINK_COMPONENT",
        "OPTIONAL",
        "EXCLUDE_FROM_ALL",
        "NAMELINK_ONLY",
        "NAMELINK_SKIP",
    }
    # Keywords that end the file list of install(FILES ...).
    _INSTALL_FILES_KEYWORDS = {
        "TYPE",
        "DESTINATION",
        "PERMISSIONS",
        "CONFIGURATIONS",
        "COMPONENT",
        "RENAME",
        "OPTIONAL",
        "EXCLUDE_FROM_ALL",
    }
    # Constants that make if(<constant>) always true or always false.
    _TRUE_CONSTANTS = {"1", "ON", "YES", "TRUE", "Y"}
    _FALSE_CONSTANTS = {"0", "OFF", "NO", "FALSE", "N", "IGNORE", "NOTFOUND", ""}

    class _InstallState:
        """What the walked commands install, collected across the whole file."""

        def __init__(self):
            self.calls_beman_install_library = False
            self.export_sets = set()
            self.namespaced_export_sets = set()
            # The last EXPORT_NAME set on <library_name>; CMake uses the final value.
            self.export_name = None
            self.installs_config_file = False

    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config)

    def check(self):
        state = self._InstallState()
        self._walk(list(self.get_cmake_parse_tree()), {}, {}, state, 0)

        if state.calls_beman_install_library:
            return True

        if (
            state.export_sets & state.namespaced_export_sets
            and state.export_name == self.short_name
            and state.installs_config_file
        ):
            return True

        self.log(
            f"Missing install of '{self.library_name}-config.cmake' exporting '{self.library_alias}' "
            "in the root CMakeLists.txt. "
            f"Expected beman_install_library({self.library_name} TARGETS {self.library_name} ...) "
            f"without a NAMESPACE other than '{self._BEMAN_NAMESPACE}', or a hand-written config package: "
            f"install(TARGETS {self.library_name} ... EXPORT <set>), EXPORT_NAME '{self.short_name}' on "
            f"'{self.library_name}', install(EXPORT <set> ... NAMESPACE {self._BEMAN_NAMESPACE}) and "
            f"install(FILES ... {self.library_name}-config.cmake). "
            "Please update the CMakeLists.txt file according to the Beman Standard. "
            "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakeconfig for more information."
        )
        return False

    def fix(self):
        self.log(
            "beman-tidy cannot automatically fix cmake.config. "
            f"Please update the root CMakeLists.txt file so that it calls "
            f"beman_install_library({self.library_name} TARGETS {self.library_name}). "
            "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakeconfig for more information."
        )
        return False

    def _walk(self, nodes, variables, functions, state, depth):
        """
        Evaluate the nodes in order. variables maps names to ';'-separated values;
        functions maps lower-case names to their function() / macro() definitions.
        """
        for node in nodes:
            if isinstance(node, (Function, Macro)):
                if node.args:
                    functions[node.args[0].value.lower()] = node
                continue

            if isinstance(node, If):
                condition = self._constant_condition(node.args, variables)
                if condition is not False:
                    self._walk(node.if_true or [], variables, functions, state, depth)
                if condition is not True:
                    self._walk(node.if_false or [], variables, functions, state, depth)
                continue

            if isinstance(node, While):
                # A while() body never runs if its condition is constantly false.
                if self._constant_condition(node.args, variables) is not False:
                    self._walk(node.body or [], variables, functions, state, depth)
                continue

            if isinstance(node, (ForEach, Block)):
                self._walk(node.body or [], variables, functions, state, depth)
                continue

            if isinstance(node, Command):
                identifier = node.identifier.lower()
            else:
                identifier = type(node).__name__.lower()
            args = self._resolve_args(getattr(node, "args", None) or [], variables)

            definition = functions.get(identifier)
            if definition is not None and identifier != self._BEMAN_INSTALL_LIBRARY:
                if depth < self._MAX_CALL_DEPTH:
                    self._call(definition, args, variables, functions, state, depth + 1)
                continue

            self._evaluate_command(identifier, args, variables, state)

    def _call(self, definition, args, variables, functions, state, depth):
        """
        Walk the body of a called function() / macro() with its parameters bound to
        the call arguments.
        """
        parameters = [parameter.value for parameter in definition.args[1:]]
        if len(args) < len(parameters):
            # CMake rejects a call with fewer arguments than parameters.
            return
        bindings = dict(zip(parameters, args))
        bindings["ARGC"] = str(len(args))
        bindings["ARGV"] = ";".join(args)
        bindings["ARGN"] = ";".join(args[len(parameters) :])
        for index, arg in enumerate(args):
            bindings[f"ARGV{index}"] = arg

        if isinstance(definition, Function):
            # A function has its own variable scope, with the parameters as variables.
            self._walk(
                definition.body or [],
                {**variables, **bindings},
                functions,
                state,
                depth,
            )
            return

        # A macro replaces its parameter references with the arguments and otherwise
        # shares the caller's variables, so changes to other variables are kept.
        scope = {**variables, **bindings}
        self._walk(definition.body or [], scope, functions, state, depth)
        for name in list(variables):
            if name not in scope and name not in bindings:
                del variables[name]
        for name, value in scope.items():
            if name not in bindings:
                variables[name] = value

    def _evaluate_command(self, identifier, args, variables, state):
        if identifier == "project" and args:
            variables["PROJECT_NAME"] = args[0]
        elif identifier == "set" and args:
            name, values = args[0], args[1:]
            if "CACHE" in values:
                values = values[: values.index("CACHE")]
            elif values[-1:] == ["PARENT_SCOPE"]:
                # Sets the variable in the parent scope only.
                return
            if values:
                variables[name] = ";".join(values)
            else:
                variables.pop(name, None)
        elif identifier == "unset" and args:
            variables.pop(args[0], None)
        elif identifier == "option" and args:
            # option() does not override a variable that is already set.
            variables.setdefault(args[0], args[2] if len(args) >= 3 else "OFF")
        elif identifier == self._BEMAN_INSTALL_LIBRARY:
            if self._is_beman_install_library_for_library(args):
                state.calls_beman_install_library = True
        elif identifier == "install" and args:
            self._evaluate_install(args, state)
        elif identifier == "set_target_properties":
            self._evaluate_set_target_properties(args, state)
        elif identifier == "set_property" and args[:1] == ["TARGET"]:
            self._evaluate_set_property(args[1:], state)

    def _constant_condition(self, condition_args, variables):
        """
        Return True / False for if(<constant>), e.g. if(FALSE) or if(${VAR}) where VAR
        holds a constant, and None for any other condition.
        """
        if len(condition_args) != 1:
            return None
        value = self._resolve(condition_args[0].value, variables).upper()
        if value in self._TRUE_CONSTANTS:
            return True
        if value in self._FALSE_CONSTANTS or value.endswith("-NOTFOUND"):
            return False
        try:
            return float(value) != 0
        except ValueError:
            return None

    def _resolve(self, value, variables):
        for _ in range(self._MAX_RESOLVE_DEPTH):
            resolved = self._VARIABLE_REFERENCE.sub(
                lambda match: variables.get(match.group(1), match.group(0)), value
            )
            if resolved == value:
                break
            value = resolved
        return value

    def _resolve_args(self, raw_args, variables):
        """Resolve variables in all arguments and expand ';'-separated lists."""
        args = []
        for arg in raw_args:
            args.extend(
                item for item in self._resolve(arg.value, variables).split(";") if item
            )
        return args

    @staticmethod
    def _keyword_values(args, keywords):
        """Group the arguments that follow each keyword, e.g. {"TARGETS": [...]}."""
        values = {}
        current = None
        for arg in args:
            if arg in keywords:
                current = arg
                values.setdefault(current, [])
            elif current is not None:
                values[current].append(arg)
        return values

    def _is_beman_install_library_for_library(self, args):
        if not args or args[0] != self.library_name:
            return False
        values = self._keyword_values(args[1:], self._BEMAN_INSTALL_LIBRARY_KEYWORDS)
        if self.library_name not in values.get("TARGETS", []):
            return False
        return values.get("NAMESPACE", [self._BEMAN_NAMESPACE]) == [self._BEMAN_NAMESPACE]

    def _evaluate_install(self, args, state):
        mode = args[0]
        if mode == "TARGETS":
            targets = []
            for arg in args[1:]:
                if arg in self._INSTALL_TARGETS_KEYWORDS:
                    break
                targets.append(arg)
            if self.library_name in targets and "EXPORT" in args:
                export_index = args.index("EXPORT")
                if export_index + 1 < len(args):
                    state.export_sets.add(args[export_index + 1])
        elif mode == "EXPORT" and len(args) >= 2:
            for keyword, value in zip(args, args[1:]):
                if keyword == "NAMESPACE" and value == self._BEMAN_NAMESPACE:
                    state.namespaced_export_sets.add(args[1])
        elif mode == "FILES":
            files = []
            for arg in args[1:]:
                if arg in self._INSTALL_FILES_KEYWORDS:
                    break
                files.append(arg)
            # RENAME <name> gives the installed name of the (single) file.
            rename = self._keyword_values(args[1:], self._INSTALL_FILES_KEYWORDS).get(
                "RENAME"
            )
            if rename:
                installed_names = rename[:1]
            else:
                installed_names = [path.split("/")[-1] for path in files]
            if f"{self.library_name}-config.cmake" in installed_names:
                state.installs_config_file = True

    def _evaluate_set_target_properties(self, args, state):
        """
        Track set_target_properties(<targets> PROPERTIES <name> <value> ...) on
        <library_name>.
        """
        if "PROPERTIES" not in args:
            return
        index = args.index("PROPERTIES")
        targets, properties = args[:index], args[index + 1 :]
        if self.library_name not in targets:
            return
        for name, value in zip(properties[0::2], properties[1::2]):
            if name == "EXPORT_NAME":
                state.export_name = value

    def _evaluate_set_property(self, args, state):
        """
        Track set_property(TARGET <targets> [APPEND | APPEND_STRING] PROPERTY EXPORT_NAME
        [<value>]) on <library_name>.
        """
        if "PROPERTY" not in args:
            return
        index = args.index("PROPERTY")
        targets, values = args[:index], args[index + 1 :]
        if self.library_name not in targets or values[:1] != ["EXPORT_NAME"]:
            return
        if "APPEND" in targets or "APPEND_STRING" in targets:
            # Appending to EXPORT_NAME yields a value that is not a plain short name.
            state.export_name = None
        else:
            state.export_name = ";".join(values[1:]) or None


# TODO cmake.passive_targets


@register_beman_standard_check("cmake.skip_tests")
class CMakeSkipTestsCheck(CMakeBaseCheck):
    _SUBDIR_NAME = "tests"
    _STANDARD_ANCHOR = "cmakeskip_tests"

    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config)

    def _build_option_name(self):
        return f"BEMAN_{self.short_name.upper()}_BUILD_TESTS"

    def check(self):
        content = self.read()
        option_name = self._build_option_name()

        if not cmake_build_skip_subdir_option_pattern(option_name).search(content):
            self.log(
                f"Missing or invalid CMake option '{option_name}' with default "
                f"'${{PROJECT_IS_TOP_LEVEL}}'. "
                "Please update the CMakeLists.txt file according to the Beman Standard. "
                f"See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#{self._STANDARD_ANCHOR} for more information."
            )
            return False

        ast_tree = list(self.get_cmake_parse_tree())
        if cmake_has_unguarded_subdirectory(ast_tree, self._SUBDIR_NAME, option_name):
            self.log(
                f"Tests are not guarded by 'if({option_name})' before "
                "'add_subdirectory(tests...)'. "
                "Please update the CMakeLists.txt file according to the Beman Standard. "
                f"See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#{self._STANDARD_ANCHOR} for more information."
            )
            return False

        return True

    def fix(self):
        option_name = self._build_option_name()
        self.log(
            "Please update the CMakeLists.txt file so that tests are controlled by "
            f"'option({option_name} ... ${{PROJECT_IS_TOP_LEVEL}})' "
            f"and guarded by 'if({option_name})' before "
            "'add_subdirectory(tests...)'. "
            f"See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#{self._STANDARD_ANCHOR} for more information."
        )
        return False


@register_beman_standard_check("cmake.skip_examples")
class CMakeSkipExamplesCheck(CMakeBaseCheck):
    _SUBDIR_NAME = "examples"
    _STANDARD_ANCHOR = "cmakeskip_examples"

    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config)

    def _build_option_name(self):
        return f"BEMAN_{self.short_name.upper()}_BUILD_EXAMPLES"

    def check(self):
        content = self.read()
        option_name = self._build_option_name()

        if not cmake_build_skip_subdir_option_pattern(option_name).search(content):
            self.log(
                f"Missing or invalid CMake option '{option_name}' with default "
                f"'${{PROJECT_IS_TOP_LEVEL}}'. "
                "Please update the CMakeLists.txt file according to the Beman Standard. "
                f"See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#{self._STANDARD_ANCHOR} for more information."
            )
            return False

        ast_tree = list(self.get_cmake_parse_tree())
        if cmake_has_unguarded_subdirectory(ast_tree, self._SUBDIR_NAME, option_name):
            self.log(
                f"Examples are not guarded by 'if({option_name})' before "
                "'add_subdirectory(examples...)'. "
                "Please update the CMakeLists.txt file according to the Beman Standard. "
                f"See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#{self._STANDARD_ANCHOR} for more information."
            )
            return False

        return True

    def fix(self):
        option_name = self._build_option_name()
        self.log(
            "Please update the CMakeLists.txt file so that examples are controlled by "
            f"'option({option_name} ... ${{PROJECT_IS_TOP_LEVEL}})' "
            f"and guarded by 'if({option_name})' before "
            "'add_subdirectory(examples...)'. "
            f"See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#{self._STANDARD_ANCHOR} for more information."
        )
        return False


# TODO cmake.avoid_passthroughs
