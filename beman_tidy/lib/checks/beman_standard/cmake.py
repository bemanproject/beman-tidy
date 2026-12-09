#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

from abc import ABC
from collections.abc import Iterable
from pathlib import Path
import re

import cmake_parser
from cmake_parser.ast import AstNode, Command, If, Option
from cmake_parser.error import CMakeError

from beman_tidy.lib.utils.cmake import (
    cmake_build_skip_subdir_option_pattern,
    cmake_has_unguarded_subdirectory,
)
from beman_tidy.lib.utils.file import get_cmake_files, get_cmakelists_files
from beman_tidy.lib.utils.string import normalize_path_for_display

from ..system.registry import register_beman_standard_check
from ..base.file_base_check import FileBaseCheck
from ...utils.config import get_ignore_matcher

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


@register_beman_standard_check("cmake.no_single_use_vars")
class CMakeNoSingleUseVarsCheck(CMakeBaseCheck):
    # Variables that CMake itself reads, so setting them has an effect even
    # when the CMakeLists.txt references them once or never.
    _IMPLICITLY_CONSUMED_VARS = {"BUILD_SHARED_LIBS", "BUILD_TESTING"}

    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config)

    @classmethod
    def _is_implicitly_consumed(cls, var_name):
        # CMAKE_* variables configure CMake; ENV{...} reaches child processes.
        return (
            var_name.startswith("CMAKE_")
            or var_name.startswith("ENV{")
            or var_name in cls._IMPLICITLY_CONSUMED_VARS
        )

    @staticmethod
    def _sets_cache_or_parent_scope(args):
        # CMake keywords are case-sensitive: set(MODE cache) sets MODE to "cache".
        # Signatures: set(<var> <value>... CACHE <type> <docstring> [FORCE])
        # and set(<var> <value>... PARENT_SCOPE).
        values = [arg.value for arg in args[1:]]
        return "CACHE" in values or (values and values[-1] == "PARENT_SCOPE")

    # Condition operators whose operand is a name of something other than a
    # variable (a command, policy, target, test or file).
    _NON_VARIABLE_UNARY_OPERATORS = {
        "COMMAND", "POLICY", "TARGET", "TEST", "EXISTS", "IS_READABLE",
        "IS_WRITABLE", "IS_EXECUTABLE", "IS_DIRECTORY", "IS_SYMLINK", "IS_ABSOLUTE",
    }

    @classmethod
    def _condition_reads(cls, args):
        """
        Return the condition operands that CMake may read as variable names.
        Quoted and bracket arguments are never dereferenced (policy CMP0054),
        nor are the operands of TARGET, COMMAND, EXISTS and the like, the regex
        of MATCHES, or the files of IS_NEWER_THAN.
        """
        def raw_value(index):
            if 0 <= index < len(args) and args[index].kind == "RAW":
                return args[index].value
            return None

        reads = []
        for i, arg in enumerate(args):
            if arg.kind != "RAW":
                continue
            previous = raw_value(i - 1)
            if (
                previous in cls._NON_VARIABLE_UNARY_OPERATORS
                or previous in ("MATCHES", "IS_NEWER_THAN")
                or raw_value(i + 1) == "IS_NEWER_THAN"
            ):
                continue
            reads.append(arg.value)
        return reads

    @classmethod
    def _bare_name_reads(cls, command):
        """
        Return the arguments of command that CMake reads as variable names
        without '${}': conditions of if() / elseif() / while(), the lists of
        foreach(... IN LISTS | ZIP_LISTS ...), the <list> of list(), the <var> of
        string(APPEND | PREPEND) and the <path-var> of cmake_path(). Other bare
        arguments are literals.
        """
        identifier = command.identifier.lower()
        args = [arg.value for arg in command.args]

        if identifier in ("if", "elseif", "while"):
            return cls._condition_reads(command.args)
        if identifier == "foreach":
            reads, in_lists = [], False
            for arg in args[1:]:
                if arg in ("LISTS", "ZIP_LISTS"):
                    in_lists = True
                elif arg in ("IN", "ITEMS", "RANGE"):
                    in_lists = False
                elif in_lists:
                    reads.append(arg)
            return reads
        if identifier == "list" and len(args) >= 2:
            return [args[1]]
        if identifier == "string" and len(args) >= 2 and args[0] in ("APPEND", "PREPEND"):
            return [args[1]]
        # Every cmake_path() subcommand but COMPARE and CONVERT (which take
        # strings) and SET (which assigns) reads <path-var>.
        if (
            identifier == "cmake_path"
            and len(args) >= 2
            and args[0] not in ("COMPARE", "CONVERT", "SET")
        ):
            return [args[1]]
        return []

    @classmethod
    def _count_references(cls, commands, var_name):
        """
        Count the uses of var_name: '${var_name}' expansions in unquoted and
        quoted arguments, plus bare names where CMake reads a variable by name
        (see _bare_name_reads). Comments and bracket arguments, which CMake
        does not expand, are not counted.
        """
        expansion = re.compile(r"\$\{" + re.escape(var_name) + r"\}")
        references = 0
        for command in commands:
            for arg in command.args:
                if arg.kind != "BRACKETED":
                    references += len(expansion.findall(arg.value))
            references += cls._bare_name_reads(command).count(var_name)
        return references

    @staticmethod
    def _split_function_scopes(commands):
        """
        Split commands into those of the file scope and the body of each
        function(), which runs in a variable scope of its own. Macro bodies run
        in their caller's scope, so they stay in the file scope.
        """
        file_scope, function_scopes, depth = [], [], 0
        for command in commands:
            identifier = command.identifier.lower()
            if identifier == "function":
                if depth == 0:
                    function_scopes.append([])
                depth += 1
                continue
            if identifier == "endfunction" and depth > 0:
                depth -= 1
                continue
            (function_scopes[-1] if depth else file_scope).append(command)
        return file_scope, function_scopes

    @classmethod
    def _single_use_vars(cls, scope_commands, reference_commands):
        """
        Return the variables set exactly once in scope_commands (a plain set(),
        without CACHE or PARENT_SCOPE) and used exactly once in reference_commands.
        """
        set_counts = {}
        for command in scope_commands:
            if command.identifier.lower() != "set" or len(command.args) < 2:
                continue
            if cls._sets_cache_or_parent_scope(command.args):
                continue
            var_name = command.args[0].value
            set_counts[var_name] = set_counts.get(var_name, 0) + 1

        return [
            var_name
            for var_name, count in set_counts.items()
            # A variable set more than once is not a simple named constant.
            if count == 1
            and not cls._is_implicitly_consumed(var_name)
            and cls._count_references(reference_commands, var_name) == 1
        ]

    def _other_cmake_commands(self):
        """
        Return the commands of the repository's other CMake files.

        A variable set in the top-level CMakeLists.txt is also visible in every
        add_subdirectory() scope and in include()d files, so its references there
        count too. Ignored paths are skipped. A CMakeLists.txt that is not the
        repository's top-level file has no such files to scan.
        """
        root_cmake = Path("CMakeLists.txt")
        if self.path.resolve() != (self.repo_path / root_cmake).resolve():
            return []

        commands = []
        ignores = get_ignore_matcher(self.repo_info)
        for relative_path in get_cmake_files(self.repo_path, ignores=ignores):
            if relative_path == root_cmake:
                continue
            try:
                content = (self.repo_path / relative_path).read_text(encoding="utf-8")
                commands.extend(
                    item
                    for item in cmake_parser.parser.parse_raw(content, skip_comments=True)
                    if isinstance(item, Command)
                )
            except (OSError, UnicodeDecodeError, CMakeError):
                # A file that cannot be read or parsed adds no references.
                continue
        return commands

    def check(self):
        commands = [
            item for item in self.get_cmake_parse_raw() if isinstance(item, Command)
        ]
        file_scope, function_scopes = self._split_function_scopes(commands)

        # File-scope variables are visible in function bodies and in the other
        # CMake files; a function's locals are visible only in its body.
        single_use_vars = self._single_use_vars(
            file_scope, commands + self._other_cmake_commands()
        )
        for body in function_scopes:
            for var_name in self._single_use_vars(body, body):
                if var_name not in single_use_vars:
                    single_use_vars.append(var_name)

        if single_use_vars:
            self.log(
                "Avoid using set() for variables that are referenced only once. "
                f"Single-use variables: {', '.join(single_use_vars)}. "
                "Please update the CMakeLists.txt file according to the Beman Standard. "
                "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakeno_single_use_vars for more information."
            )
            return False

        return True

    def fix(self):
        self.log(
            "Please inline single-use set() variables directly where they are referenced. "
            "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakeno_single_use_vars for more information."
        )
        return False


# Commands allowed in a root CMakeLists.txt that only forwards to one subdirectory.
# include() is not listed: the included file may define the project's targets.
_PASSTHROUGH_ALLOWED_COMMANDS = frozenset({
    "cmake_minimum_required",
    "project",
    "add_subdirectory",
})

# Root add_subdirectory() targets that only lead to another passthrough level.
_SHALLOW_ROOT_SUBDIRECTORIES = frozenset({"src", "beman"})


def _commands(ast):
    """Return the Command nodes of a raw CMake AST."""
    return [item for item in ast if isinstance(item, Command)]


def _identifier(command):
    """CMake command names are case-insensitive."""
    return command.identifier.lower()


def _subdirectory(command):
    """Return the normalized first argument of add_subdirectory(), e.g. './src/' -> 'src'."""
    if not command.args:
        return ""
    subdir = command.args[0].value.strip('"').strip()
    while subdir.startswith("./"):
        subdir = subdir[2:]
    return subdir.rstrip("/")


@register_beman_standard_check("cmake.avoid_passthroughs")
class CMakeAvoidPassthroughsCheck(CMakeBaseCheck):
    """
    [cmake.avoid_passthroughs]
    Recommendation: Avoid CMakeLists.txt files consisting of a single add_subdirectory call.

    Checks:
    - The root CMakeLists.txt does not call add_subdirectory(src) or add_subdirectory(beman).
    - The root CMakeLists.txt is not only boilerplate plus one shallow add_subdirectory().
    - No other CMakeLists.txt in the repository consists of a single add_subdirectory() call.
    """

    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config)

    def _has_shallow_root_add_subdirectory(self, commands):
        return any(
            _identifier(command) == "add_subdirectory"
            and _subdirectory(command) in _SHALLOW_ROOT_SUBDIRECTORIES
            for command in commands
        )

    def _is_passthrough_only(self, commands):
        identifiers = [_identifier(command) for command in commands]
        if any(identifier not in _PASSTHROUGH_ALLOWED_COMMANDS for identifier in identifiers):
            return False

        subdirectories = [
            _subdirectory(command)
            for command in commands
            if _identifier(command) == "add_subdirectory"
        ]
        return len(subdirectories) == 1 and "/" not in subdirectories[0]

    @staticmethod
    def _is_single_add_subdirectory(commands):
        return len(commands) == 1 and _identifier(commands[0]) == "add_subdirectory"

    def _get_passthrough_subdirectory_files(self):
        """
        Return the non-root CMakeLists.txt files that consist of a single add_subdirectory() call.
        Only runs when checking the repository's own root CMakeLists.txt.
        """
        root_cmakelists = self.repo_path / "CMakeLists.txt"
        if self.path != root_cmakelists:
            return []

        passthrough_files = []
        ignores = get_ignore_matcher(self.repo_info)
        for relative_path in get_cmakelists_files(self.repo_path, ignores=ignores):
            path = self.repo_path / relative_path
            if path == root_cmakelists:
                continue

            display_path = normalize_path_for_display(path, self.repo_path)
            try:
                content = path.read_text(encoding="utf-8", errors="replace")
                # parse_raw() is lazy: materialize it here so parse errors are caught.
                commands = _commands(cmake_parser.parser.parse_raw(content, skip_comments=True))
            except (OSError, cmake_parser.error.CMakeParseError):
                self.log(
                    f"Unable to read or parse '{display_path}'; skipping it. "
                    "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakeavoid_passthroughs "
                    "for more information."
                )
                continue

            if self._is_single_add_subdirectory(commands):
                passthrough_files.append(path)

        return passthrough_files

    def check(self):
        commands = _commands(self.get_cmake_parse_raw())

        if self._has_shallow_root_add_subdirectory(commands):
            self.log(
                "Root CMakeLists.txt uses a shallow add_subdirectory passthrough "
                "(e.g. add_subdirectory(src) or add_subdirectory(beman)). "
                "Prefer add_subdirectory(include/beman/<short_name>) or "
                "add_subdirectory(src/beman/<short_name>) directly. "
                "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakeavoid_passthroughs "
                "for more information."
            )
            return False

        if self._is_passthrough_only(commands):
            self.log(
                "CMakeLists.txt consists only of boilerplate commands and a single "
                "shallow add_subdirectory passthrough. "
                "Prefer add_subdirectory(include/beman/<short_name>) or "
                "add_subdirectory(src/beman/<short_name>) directly. "
                "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakeavoid_passthroughs "
                "for more information."
            )
            return False

        passthrough_files = self._get_passthrough_subdirectory_files()
        for path in passthrough_files:
            display_path = normalize_path_for_display(path, self.repo_path)
            self.log(
                f"{display_path} consists of a single add_subdirectory() call. "
                "Call add_subdirectory() with the full path from the parent CMakeLists.txt instead. "
                "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakeavoid_passthroughs "
                "for more information."
            )

        return not passthrough_files

    def fix(self):
        self.log(
            "Please replace shallow add_subdirectory passthroughs with direct paths "
            "such as add_subdirectory(include/beman/<short_name>) or "
            "add_subdirectory(src/beman/<short_name>). "
            "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakeavoid_passthroughs "
            "for more information."
        )
        return False
