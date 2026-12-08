#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

import json
import os
import re
from abc import ABC
from collections.abc import Iterable
from pathlib import Path

import cmake_parser
from cmake_parser.ast import AstNode, Command, If, Include, Option, Set

from beman_tidy.lib.utils.cmake import (
    cmake_build_skip_subdir_option_pattern,
    cmake_has_unguarded_subdirectory,
)

from ..system.registry import register_beman_standard_check
from ..base.base_check import BaseCheck
from ..base.file_base_check import FileBaseCheck
from ...utils.config import get_ignore_matcher
from ...utils.file import get_cmake_files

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


@register_beman_standard_check("cmake.passive_projects")
class CMakePassiveProjectsCheck(BaseCheck):
    """
    [cmake.passive_projects]
    Requirement: CMake projects must not adjust user-specified compilation flags.

    Reports CMake code that overrides the user's compilation settings:
    CMAKE_C_FLAGS*, CMAKE_CXX_FLAGS*, CMAKE_{EXE,SHARED,MODULE,STATIC}_LINKER_FLAGS*,
    CMAKE_CXX_STANDARD, CMAKE_CXX_STANDARD_REQUIRED, CMAKE_CXX_EXTENSIONS,
    CMAKE_POSITION_INDEPENDENT_CODE and CMAKE_INTERPROCEDURAL_OPTIMIZATION*.
    It reports set() of such a variable (unless it is a CACHE entry without
    FORCE, which keeps the user's value), and string()/list() calls that
    append to or prepend to it.

    Directory-level add_compile_options() / add_compile_definitions() are not
    checked yet.

    Not reported, because they don't override the user's settings:
    - toolchain files (files named like a toolchain, or used as toolchainFile /
      CMAKE_TOOLCHAIN_FILE in CMake presets) and the CMake files they include,
      unless project code (a CMakeLists.txt or a file it includes) includes
      them too,
    - defaults set only when the user gave none, i.e. inside
      if(NOT DEFINED <variable>) or if(NOT <variable>).

    A file that cannot be parsed is scanned line by line instead, without
    if() guards; a file that cannot be read fails the check.
    """

    # Each pattern also matches the per-configuration variants (_<CONFIG>).
    _FLAGS_VARIABLE_RE = re.compile(
        r"^CMAKE_(?:(?:C|CXX)_FLAGS"
        r"|(?:EXE|SHARED|MODULE|STATIC)_LINKER_FLAGS"
        r"|INTERPROCEDURAL_OPTIMIZATION)(_[A-Z0-9_]+)?$"
    )
    _STANDARD_VARIABLES = (
        "CMAKE_CXX_STANDARD",
        "CMAKE_CXX_STANDARD_REQUIRED",
        "CMAKE_CXX_EXTENSIONS",
        "CMAKE_POSITION_INDEPENDENT_CODE",
    )
    _MODIFY_COMMANDS = {
        "string": ("APPEND", "PREPEND"),
        "list": ("APPEND", "PREPEND", "INSERT", "REMOVE_ITEM", "TRANSFORM"),
    }
    _TOOLCHAIN_NAME_RE = re.compile(r"toolchain", re.IGNORECASE)
    _PRESET_FILES = ("CMakePresets.json", "CMakeUserPresets.json")
    _LIST_DIR_PREFIX_RE = re.compile(r"^\$\{CMAKE_CURRENT_LIST_DIR\}/?")
    _TOP_DIR_PREFIX_RE = re.compile(
        r"^\$\{(?:sourceDir|CMAKE_SOURCE_DIR|PROJECT_SOURCE_DIR)\}/?"
    )
    _CURRENT_SOURCE_DIR_PREFIX_RE = re.compile(r"^\$\{CMAKE_CURRENT_SOURCE_DIR\}/?")
    # Fallback for files that cannot be parsed: command names are
    # case-insensitive, variable names are not.
    _FALLBACK_SET_RE = re.compile(r'^\s*(?i:set)\s*\(\s*"?([A-Za-z0-9_]+)"?(.*)$')
    _FALLBACK_MODIFY_RE = re.compile(
        r'^\s*(?i:(string|list))\s*\(\s*([A-Za-z_]+)\s+"?([A-Za-z0-9_]+)"?'
    )

    @classmethod
    def _is_forbidden_variable(cls, name):
        return name in cls._STANDARD_VARIABLES or bool(
            cls._FLAGS_VARIABLE_RE.match(name)
        )

    def _read(self, rel_path):
        """
        Returns the content of a CMake file, or None if it cannot be read.
        """
        try:
            return (self.repo_path / rel_path).read_text(
                encoding="utf-8", errors="ignore"
            )
        except OSError as e:
            self.log(f"{rel_path}: cannot read CMake file ({e}).")
            return None

    def _parse(self, rel_path, content):
        """
        Returns the parse tree of a CMake file, or None if it cannot be parsed.
        """
        try:
            return list(cmake_parser.parser.parse_tree(content, skip_comments=True))
        except Exception as e:
            self.log(
                f"{rel_path}: cannot parse CMake file ({e}); "
                "checking it line by line, without if() guards."
            )
            return None

    @classmethod
    def _walk(cls, nodes):
        for node in nodes or []:
            yield node
            if isinstance(node, If):
                yield from cls._walk(node.if_true)
                yield from cls._walk(node.if_false)
            else:
                yield from cls._walk(getattr(node, "body", None))

    def _resolve(self, path, base_dir, known, in_toolchain):
        """
        Resolves a path from include() or a preset to a known repository-relative
        CMake file, or returns None.

        Relative paths and ${CMAKE_CURRENT_SOURCE_DIR} refer to the current
        source directory: the top-level one while a toolchain file runs, the
        including CMakeLists.txt's directory in project code.
        """
        source_dir = Path(".") if in_toolchain else base_dir
        if self._TOP_DIR_PREFIX_RE.match(path):
            candidates = [Path(self._TOP_DIR_PREFIX_RE.sub("", path))]
        elif self._CURRENT_SOURCE_DIR_PREFIX_RE.match(path):
            candidates = [source_dir / self._CURRENT_SOURCE_DIR_PREFIX_RE.sub("", path)]
        elif self._LIST_DIR_PREFIX_RE.match(path):
            candidates = [base_dir / self._LIST_DIR_PREFIX_RE.sub("", path)]
        else:
            # Also accept paths relative to the including file.
            candidates = [source_dir / path, base_dir / path]

        for candidate in candidates:
            if "${" in str(candidate) or candidate.is_absolute():
                continue
            normalized = Path(os.path.normpath(candidate))
            if normalized in known:
                return normalized
        return None

    def _get_preset_toolchain_paths(self):
        """
        Returns the toolchain file paths named in the repository's CMake presets.
        """
        paths = []
        for preset_file in self._PRESET_FILES:
            try:
                presets = json.loads(
                    (self.repo_path / preset_file).read_text(encoding="utf-8")
                )
            except (OSError, ValueError):
                continue
            for preset in (
                presets.get("configurePresets", []) if isinstance(presets, dict) else []
            ):
                if not isinstance(preset, dict):
                    continue
                toolchain = preset.get("toolchainFile")
                cache_variables = preset.get("cacheVariables")
                if not toolchain and isinstance(cache_variables, dict):
                    toolchain = cache_variables.get("CMAKE_TOOLCHAIN_FILE")
                    if isinstance(toolchain, dict):
                        toolchain = toolchain.get("value")
                if isinstance(toolchain, str):
                    paths.append(toolchain)
        return paths

    def _include_closure(self, roots, trees, known, in_toolchain):
        """
        Returns the roots and the known CMake files they include, transitively.
        """
        reached = set(roots)
        pending = list(roots)
        while pending:
            current = pending.pop()
            for node in self._walk(trees.get(current)):
                if not isinstance(node, Include) or not node.args:
                    continue
                included = self._resolve(
                    node.args[0].value, current.parent, known, in_toolchain
                )
                if included is not None and included not in reached:
                    reached.add(included)
                    pending.append(included)
        return reached

    def _get_toolchain_files(self, cmake_files, trees):
        """
        Returns the files that only run as part of a toolchain: the toolchain
        files and the CMake files they include, minus anything project code
        (a CMakeLists.txt or a file it includes) also includes.
        """
        known = set(cmake_files)
        toolchains = {p for p in cmake_files if self._TOOLCHAIN_NAME_RE.search(p.name)}
        for path in self._get_preset_toolchain_paths():
            resolved = self._resolve(path, Path("."), known, in_toolchain=True)
            if resolved is not None:
                toolchains.add(resolved)

        project_roots = {p for p in cmake_files if p.name == "CMakeLists.txt"}
        project_code = self._include_closure(
            project_roots, trees, known, in_toolchain=False
        )
        toolchain_code = self._include_closure(
            toolchains, trees, known, in_toolchain=True
        )
        return toolchain_code - project_code

    @staticmethod
    def _get_default_guarded_variable(if_args):
        """
        Returns <variable> for if(NOT DEFINED <variable>) and if(NOT <variable>),
        whose body only sets a default, or None.
        """
        values = [arg.value for arg in if_args or []]
        if (
            len(values) == 3
            and values[0].upper() == "NOT"
            and values[1].upper() == "DEFINED"
        ):
            return values[2]
        if len(values) == 2 and values[0].upper() == "NOT":
            return values[1]
        return None

    @classmethod
    def _get_overridden_variable(cls, node):
        """
        Returns the forbidden variable that a set(), string() or list() node
        overrides, or None.
        """
        args = [arg.value for arg in node.args or []]
        if isinstance(node, Set):
            if not args or not cls._is_forbidden_variable(args[0]):
                return None
            upper_args = [arg.upper() for arg in args[1:]]
            if "CACHE" in upper_args and "FORCE" not in upper_args:
                # A cache entry without FORCE never replaces the user's value.
                return None
            return args[0]
        if isinstance(node, Command):
            modes = cls._MODIFY_COMMANDS.get(node.identifier.lower())
            if modes and len(args) >= 2 and args[0].upper() in modes:
                if cls._is_forbidden_variable(args[1]):
                    return args[1]
        return None

    @classmethod
    def _find_overrides(cls, nodes, defaulted=frozenset()):
        """
        Yields (line, variable) for each node overriding a forbidden variable.
        """
        for node in nodes or []:
            if isinstance(node, If):
                guarded = cls._get_default_guarded_variable(node.args)
                if_true_defaulted = defaulted | {guarded} if guarded else defaulted
                yield from cls._find_overrides(node.if_true, if_true_defaulted)
                yield from cls._find_overrides(node.if_false, defaulted)
                continue

            body = getattr(node, "body", None)
            if body is not None:
                yield from cls._find_overrides(body, defaulted)
                continue

            if isinstance(node, (Set, Command)):
                variable = cls._get_overridden_variable(node)
                if variable is not None and variable not in defaulted:
                    yield node.line, variable

    @classmethod
    def _find_overrides_in_text(cls, content):
        """
        Fallback for a file that cannot be parsed: yields (line, variable) for
        each line that overrides a forbidden variable, ignoring if() guards.
        """
        for line_number, line in enumerate(content.splitlines(), start=1):
            line = line.split("#", 1)[0]
            match = cls._FALLBACK_SET_RE.match(line)
            if match:
                variable, rest = match.group(1), match.group(2).upper().split()
                if cls._is_forbidden_variable(variable) and not (
                    "CACHE" in rest and "FORCE" not in rest
                ):
                    yield line_number, variable
                continue
            match = cls._FALLBACK_MODIFY_RE.match(line)
            if match:
                command, mode, variable = match.groups()
                modes = cls._MODIFY_COMMANDS.get(command.lower(), ())
                if mode.upper() in modes and cls._is_forbidden_variable(variable):
                    yield line_number, variable

    def check(self):
        ignores = get_ignore_matcher(self.repo_info)
        cmake_files = get_cmake_files(self.repo_path, ignores=ignores)

        all_passed = True
        contents = {}
        trees = {}
        for rel_path in cmake_files:
            content = self._read(rel_path)
            if content is None:
                # A file that cannot be read cannot be shown to comply.
                all_passed = False
                continue
            contents[rel_path] = content
            tree = self._parse(rel_path, content)
            if tree is not None:
                trees[rel_path] = tree
        toolchains = self._get_toolchain_files(cmake_files, trees)

        for rel_path, content in contents.items():
            if rel_path in toolchains:
                continue
            if rel_path in trees:
                overrides = self._find_overrides(trees[rel_path])
            else:
                overrides = self._find_overrides_in_text(content)
            for line, variable in overrides:
                self.log(
                    f"{rel_path}:{line}: CMake must not set {variable}; "
                    "this overrides user build settings. "
                    "Please update CMake files according to the Beman Standard. "
                    "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakepassive_projects "
                    "for more information."
                )
                all_passed = False

        return all_passed

    def fix(self):
        self.log(
            "Please don't set compilation or linker flags, the C++ standard, "
            "CMAKE_POSITION_INDEPENDENT_CODE or CMAKE_INTERPROCEDURAL_OPTIMIZATION "
            "in CMake files; "
            "provide CMake presets or toolchain files instead. "
            "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakepassive_projects "
            "for more information."
        )
        return False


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
