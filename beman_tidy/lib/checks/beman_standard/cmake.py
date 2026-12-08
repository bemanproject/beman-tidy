#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

from abc import ABC
from collections.abc import Iterable

import cmake_parser
from cmake_parser.ast import AstNode, Command, If, Option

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


# TODO: extend check to recurse into subdirectories for full coverage
@register_beman_standard_check("cmake.implicit_defaults")
class CMakeImplicitDefaultsCheck(CMakeBaseCheck):
    """
    Flags install(TARGETS ...) DESTINATION arguments that only restate CMake's
    default for that artifact kind (see the install() documentation), i.e. those
    that can be omitted without changing where anything is installed.
    Artifact kinds without a default destination (e.g. FILE_SET CXX_MODULES,
    CXX_MODULES_BMI, INCLUDES), non-default and literal destinations, and
    targets whose kind is not known from this file are left alone.
    """

    # Only the GNUInstallDirs variables are known to match CMake's defaults:
    # literal paths may differ (e.g. CMAKE_INSTALL_LIBDIR=lib64).
    _BINDIR = frozenset({"${CMAKE_INSTALL_BINDIR}"})
    _LIBDIR = frozenset({"${CMAKE_INSTALL_LIBDIR}"})
    _INCLUDEDIR = frozenset({"${CMAKE_INSTALL_INCLUDEDIR}"})

    # Destinations CMake uses when DESTINATION is omitted, per artifact kind.
    _DEFAULT_DESTINATIONS = {
        "RUNTIME": _BINDIR,
        "LIBRARY": _LIBDIR,
        "ARCHIVE": _LIBDIR,
        "PUBLIC_HEADER": _INCLUDEDIR,
        "PRIVATE_HEADER": _INCLUDEDIR,
        "FILE_SET HEADERS": _INCLUDEDIR,
    }

    _LIBRARY_TYPES = frozenset({"STATIC", "SHARED", "MODULE", "INTERFACE", "OBJECT"})

    # Destinations a DESTINATION before any artifact kind may hold for each
    # target kind without moving that target's artifacts from their defaults.
    # Shared and module libraries (and libraries whose type depends on
    # BUILD_SHARED_LIBS) install a RUNTIME artifact to the bin directory on
    # DLL platforms, so no single directory is the default for all of them.
    # Interface libraries have no artifacts of their own.
    _GENERIC_DEFAULTS = {
        "STATIC": _LIBDIR,
        "INTERFACE": _BINDIR | _LIBDIR | _INCLUDEDIR,
        "EXECUTABLE": _BINDIR,
    }

    # Sections whose default depends on the kind of the installed targets.
    _BINARY_KINDS = frozenset({"RUNTIME", "LIBRARY", "ARCHIVE"})

    # Target kinds for which RUNTIME, LIBRARY and ARCHIVE fall back to their
    # defaults when DESTINATION is omitted. Module libraries need a LIBRARY
    # destination (before CMake 4.5) and bundles need a BUNDLE destination.
    _BINARY_SAFE_KINDS = frozenset(
        {"EXECUTABLE", "STATIC", "SHARED", "UNSPECIFIED", "INTERFACE", "OBJECT"}
    )

    # Library kinds that may be shared, i.e. a DLL plus an import library.
    _DLL_KINDS = frozenset({"SHARED", "UNSPECIFIED"})

    _HEADER_PROPERTIES = ("PUBLIC_HEADER", "PRIVATE_HEADER")

    # Keywords that start a new artifact kind section in install(TARGETS ...).
    _ARTIFACT_KINDS = frozenset(
        {
            "RUNTIME",
            "LIBRARY",
            "ARCHIVE",
            "OBJECTS",
            "FRAMEWORK",
            "BUNDLE",
            "PUBLIC_HEADER",
            "PRIVATE_HEADER",
            "RESOURCE",
            "FILE_SET",
            "CXX_MODULES_BMI",
            "INCLUDES",
        }
    )

    # Other install(TARGETS ...) keywords; they end the list of target names.
    _OPTION_KEYWORDS = frozenset(
        {
            "EXPORT",
            "DESTINATION",
            "COMPONENT",
            "PERMISSIONS",
            "CONFIGURATIONS",
            "OPTIONAL",
            "EXCLUDE_FROM_ALL",
            "NAMELINK_ONLY",
            "NAMELINK_SKIP",
            "NAMELINK_COMPONENT",
            "RUNTIME_DEPENDENCIES",
            "RUNTIME_DEPENDENCY_SET",
        }
    )

    # Sections that may be dropped entirely once their DESTINATION is removed.
    _DROPPABLE_KINDS = frozenset(
        {"RUNTIME", "LIBRARY", "ARCHIVE", "PUBLIC_HEADER", "PRIVATE_HEADER"}
    )

    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config)

    @staticmethod
    def _normalize_destination(destination):
        return destination.strip().rstrip("/")

    @staticmethod
    def _code_args(command):
        return [arg for arg in command.args if arg.kind != "COMMENT"]

    def _target_kinds(self, commands):
        """
        Maps target names defined in this file to their kind: the add_library
        type (STATIC, SHARED, MODULE, INTERFACE, OBJECT or "UNSPECIFIED", which
        depends on BUILD_SHARED_LIBS), "EXECUTABLE" or "MACOSX_BUNDLE".
        """
        # MACOSX_BUNDLE may also come from a target property or from the
        # CMAKE_MACOSX_BUNDLE variable: then no executable is known to be plain.
        bundles_elsewhere = any(
            arg.value in ("MACOSX_BUNDLE", "CMAKE_MACOSX_BUNDLE")
            for command in commands
            if command.identifier.lower() != "add_executable"
            for arg in self._code_args(command)
        )
        kinds = {}
        for command in commands:
            args = [arg.value for arg in self._code_args(command)]
            if not args:
                continue
            identifier = command.identifier.lower()
            second = args[1] if len(args) > 1 else None
            if second in ("ALIAS", "IMPORTED"):
                continue
            if identifier == "add_library":
                kinds[args[0]] = second if second in self._LIBRARY_TYPES else "UNSPECIFIED"
            elif identifier == "add_executable":
                is_bundle = bundles_elsewhere or "MACOSX_BUNDLE" in args[1:]
                kinds[args[0]] = "MACOSX_BUNDLE" if is_bundle else "EXECUTABLE"
        return kinds

    def _file_set_types(self, commands):
        """
        Maps (target, file set name) declared with target_sources() in this file
        to the set's type. TYPE is only required when a set is first declared;
        later calls may extend it without repeating TYPE. None means unknown.
        """
        types = {}
        for command in commands:
            if command.identifier.lower() != "target_sources":
                continue
            args = [arg.value for arg in self._code_args(command)]
            if not args:
                continue
            target = args[0]
            for index, arg in enumerate(args[:-1]):
                if arg != "FILE_SET":
                    continue
                key = (target, args[index + 1])
                if index + 3 < len(args) and args[index + 2] == "TYPE":
                    file_set_type = args[index + 3]
                    if types.get(key, file_set_type) != file_set_type:
                        file_set_type = None  # Conflicting types: unknown.
                    types[key] = file_set_type
                elif key not in types:
                    types[key] = self._implicit_file_set_type(key[1])
        return types

    @staticmethod
    def _implicit_file_set_type(name):
        return name if name in ("HEADERS", "CXX_MODULES") else None

    def _install_file_set_type(self, name, target_names, file_set_types):
        """
        The type of FILE_SET <name> for all installed targets, or None if it is
        not known or differs between them.
        """
        found = {
            file_set_types.get((target, name), self._implicit_file_set_type(name))
            for target in target_names
        }
        return found.pop() if len(found) == 1 else None

    def _header_properties(self, commands):
        """
        PUBLIC_HEADER / PRIVATE_HEADER target properties set in this file. Their
        headers are installed through install(TARGETS ...) too.
        """
        return {
            arg.value
            for command in commands
            if command.identifier.lower() in ("set_target_properties", "set_property")
            for arg in self._code_args(command)
            if arg.value in self._HEADER_PROPERTIES
        }

    def _generic_candidates(self, target_names, target_kinds):
        """
        Destinations that a DESTINATION given before any artifact kind may hold
        without moving the targets' own artifacts away from their defaults.
        It applies to every artifact of every target, so all must agree.
        """
        if not target_names:
            return frozenset()
        candidates = self._BINDIR | self._LIBDIR | self._INCLUDEDIR
        for name in target_names:
            candidates &= self._GENERIC_DEFAULTS.get(target_kinds.get(name), frozenset())
        return candidates

    def _find_default_destinations(
        self, command, target_kinds, file_set_types, header_properties
    ):
        """
        For one install(TARGETS ...) command, returns:
        - (kind, DESTINATION token, value token) for each DESTINATION that can
          be omitted without changing what is installed or where;
        - [kind keyword token, kind, tokens] for each artifact kind section.
        """
        args = self._code_args(command)
        if not args or args[0].value != "TARGETS":
            return [], []

        target_names = []
        for arg in args[1:]:
            if arg.value in self._ARTIFACT_KINDS or arg.value in self._OPTION_KEYWORDS:
                break
            target_names.append(arg.value)
        installed_kinds = [target_kinds.get(name) for name in target_names]

        generic = None  # (DESTINATION token, value token) before any artifact kind
        sections = []  # [kind keyword token, kind, tokens, (DESTINATION, value) or None]
        index = 0
        while index < len(args):
            arg = args[index]
            if arg.value in self._ARTIFACT_KINDS:
                kind = arg.value
                if arg.value == "FILE_SET" and index + 1 < len(args):
                    index += 1
                    file_set_type = self._install_file_set_type(
                        args[index].value, target_names, file_set_types
                    )
                    kind = f"FILE_SET {file_set_type}"
                sections.append([arg, kind, [], None])
            elif arg.value == "DESTINATION" and index + 1 < len(args):
                destination = (arg, args[index + 1])
                if sections:
                    sections[-1][2].extend(destination)
                    sections[-1][3] = destination
                else:
                    generic = destination
                index += 1
            elif sections:
                sections[-1][2].append(arg)
            index += 1

        destinations = {}
        for _, kind, _, destination in sections:
            destinations.setdefault(kind, destination)

        def is_default(kind, value):
            defaults = self._DEFAULT_DESTINATIONS.get(kind, frozenset())
            return self._normalize_destination(value.value) in defaults

        def can_omit(kind, destination):
            if not is_default(kind, destination[1]):
                return False
            if kind not in self._BINARY_KINDS:
                return True  # Header destinations do not depend on the target kind.
            # Module libraries and bundles require a destination, and an unknown
            # target may be one of them.
            if not installed_kinds or any(
                kind_ not in self._BINARY_SAFE_KINDS for kind_ in installed_kinds
            ):
                return False
            # On DLL platforms a RUNTIME or ARCHIVE destination alone selects
            # which of the DLL and its import library a shared library installs.
            if kind in ("RUNTIME", "ARCHIVE") and any(
                kind_ in self._DLL_KINDS for kind_ in installed_kinds
            ):
                other = "ARCHIVE" if kind == "RUNTIME" else "RUNTIME"
                other_destination = destinations.get(other)
                return other_destination is not None and is_default(
                    other, other_destination[1]
                )
            return True

        found = []
        generic_is_default = False
        if generic is not None:
            # Every section without its own DESTINATION falls back to the
            # generic one, and so do headers from target properties.
            affected = [kind for _, kind, _, destination in sections if destination is None]
            affected += [prop for prop in header_properties if prop not in destinations]
            value = self._normalize_destination(generic[1].value)
            generic_is_default = value in self._generic_candidates(
                target_names, target_kinds
            ) and all(is_default(kind, generic[1]) for kind in affected)
            if generic_is_default:
                found.append(("TARGETS", *generic))

        # Without its own DESTINATION a section falls back to the generic one,
        # so its own is only redundant if the generic one goes away as well.
        if generic is None or generic_is_default:
            for _, kind, _, destination in sections:
                if destination is not None and can_omit(kind, destination):
                    found.append((kind, *destination))

        return found, [section[:3] for section in sections]

    def _scan(self):
        commands = [
            command
            for command in self.get_cmake_parse_raw(skip_comments=False)
            if isinstance(command, Command)
        ]
        target_kinds = self._target_kinds(commands)
        file_set_types = self._file_set_types(commands)
        header_properties = self._header_properties(commands)
        results = []
        for command in commands:
            if command.identifier.lower() != "install":
                continue
            found, sections = self._find_default_destinations(
                command, target_kinds, file_set_types, header_properties
            )
            if found:
                results.append((command, found, sections))
        return results

    def check(self):
        results = self._scan()
        if results:
            details = ", ".join(
                f"{kind} DESTINATION {value.value} (line {value.line})"
                for _, found, _ in results
                for kind, _, value in found
            )
            self.log(
                f"install(TARGETS ...) restates CMake's default destination: {details}. "
                "Please omit DESTINATION where the CMake default is intended. "
                "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakeimplicit_defaults for more information."
            )
            return False

        return True

    @staticmethod
    def _removal_start(content, start, lower_bound):
        """
        Extends a removal backwards over the whitespace before a token, but
        never past the end of the previous token or a line ending in a comment.
        """
        index = start
        while index > lower_bound and content[index - 1] in " \t\r\n":
            index -= 1
        return index

    def fix(self):
        content = self.read()
        removals = []
        for command, found, sections in self._scan():
            all_args = command.args
            removed = set()
            for _, destination, value in found:
                removed.update({id(destination), id(value)})

            for keyword, kind, tokens in sections:
                if (
                    kind in self._DROPPABLE_KINDS
                    and tokens
                    and all(id(token) in removed for token in tokens)
                ):
                    removed.add(id(keyword))

            # Merge runs of adjacent removed tokens into one span each.
            run = None
            for position, token in enumerate(all_args):
                if id(token) in removed:
                    if run is None:
                        previous = all_args[position - 1] if position else None
                        if previous is not None and previous.kind == "COMMENT":
                            # Keep the newline that terminates the comment.
                            lower = content.rfind("\n", 0, token.span.start) + 1
                        elif previous is not None:
                            lower = previous.span.stop
                        else:
                            lower = token.span.start
                        run = [self._removal_start(content, token.span.start, lower), token.span.stop]
                    else:
                        run[1] = token.span.stop
                elif run is not None:
                    removals.append(tuple(run))
                    run = None
            if run is not None:
                removals.append(tuple(run))

        if not removals:
            return True

        for start, stop in sorted(removals, reverse=True):
            content = content[:start] + content[stop:]
        self.write(content)
        return True
