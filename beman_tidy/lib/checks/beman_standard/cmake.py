#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

import json
import os
from abc import ABC
from collections.abc import Iterable
from pathlib import Path
import re

import cmake_parser
from cmake_parser.ast import (
    AstNode,
    Block,
    Command,
    ForEach,
    Function,
    If,
    Include,
    Macro,
    Option,
    Set,
    While,
)
from cmake_parser.error import CMakeError

from beman_tidy.lib.utils.cmake import (
    cmake_build_skip_subdir_option_pattern,
    cmake_has_unguarded_subdirectory,
)
from beman_tidy.lib.utils.file import (
    get_cmake_files,
    get_cmakelists_files,
    get_matched_paths,
)
from beman_tidy.lib.utils.string import normalize_path_for_display

from ..system.registry import register_beman_standard_check
from ..base.base_check import BaseCheck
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

    def _always_builds_library(self, nodes):
        """
        True if every path through nodes reaches add_library(<library_name>):
        directly, or through an if() whose branches (including else()) all do.
        elseif() is an If node nested in if_false.
        """
        for item in nodes or []:
            if isinstance(item, Command) and self._is_library_add_library_command(item):
                return True
            if (
                isinstance(item, If)
                and self._always_builds_library(item.if_true)
                and self._always_builds_library(item.if_false)
            ):
                return True
        return False

    def _has_unconditional_library_target(self, ast_tree):
        return self._always_builds_library(ast_tree)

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


_USE_FIND_PACKAGE_DOC = (
    "https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md"
    "#cmakeuse_find_package"
)


# Root directories that hold tooling or WG21 paper sources (which may fetch
# the mpark/wg21 paper framework) rather than project CMake code.
_EXCLUDED_ROOT_DIRS = {"infra", "cmake", "papers"}

# ExternalProject_Add / FetchContent_Populate options that download content.
_DOWNLOAD_OPTIONS = {
    "URL",
    "GIT_REPOSITORY",
    "SVN_REPOSITORY",
    "HG_REPOSITORY",
    "CVS_REPOSITORY",
}


def _command_options(command):
    """
    Return the argument values of a command after its first argument (the
    target or content name), without the comments the parser keeps inside
    argument lists.
    """
    values = [arg.value for arg in command.args if getattr(arg, "kind", None) != "COMMENT"]
    return values[1:]


def _options_download(options):
    """
    Return True if ExternalProject_Add or FetchContent_Populate options make it
    download content. An explicit DOWNLOAD_COMMAND decides: an empty one
    disables the download even if a URL or repository is given.
    """
    if "DOWNLOAD_COMMAND" in options:
        index = options.index("DOWNLOAD_COMMAND")
        return index + 1 < len(options) and options[index + 1] != ""
    return any(option in _DOWNLOAD_OPTIONS for option in options)


def _find_dependency_fetch(content):
    """
    Return the name of the first command in content that fetches a dependency
    without find_package (FetchContent_Declare, or ExternalProject_Add or
    FetchContent_Populate with a download step), or None.
    """
    ast = cmake_parser.parser.parse_raw(content, skip_comments=True)
    for item in ast:
        identifier = getattr(item, "identifier", "").lower()
        if identifier == "fetchcontent_declare":
            return "FetchContent_Declare"
        if identifier == "externalproject_add" and _options_download(_command_options(item)):
            return "ExternalProject_Add"
        if identifier == "fetchcontent_populate" and _options_download(_command_options(item)):
            return "FetchContent_Populate"
    return None


@register_beman_standard_check("cmake.use_find_package")
class CMakeUseFindPackageCheck(BaseCheck):
    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config)

    def _cmake_files_to_check(self):
        """
        Every project CMake file (CMakeLists.txt and *.cmake) in the repository,
        except those under the root infra/ directory (shared Beman tooling), the
        root cmake/ directory (opt-in tooling such as dependency providers) and
        the root papers/ directory (WG21 paper sources).
        Paths ignored by the repository (built-in ignores such as build/,
        ignored_paths, .gitignore) are skipped.
        """
        ignores = get_ignore_matcher(self.repo_info, rule_name=self.name)
        candidates = get_matched_paths(self.repo_path, {".txt", ".cmake"}, ignores=ignores)
        return [
            self.repo_path / relative_path
            for relative_path in candidates
            if relative_path.parts[0] not in _EXCLUDED_ROOT_DIRS
            and (relative_path.name == "CMakeLists.txt" or relative_path.suffix == ".cmake")
        ]

    def check(self):
        for cmake_file in self._cmake_files_to_check():
            try:
                content = cmake_file.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue

            display_path = normalize_path_for_display(cmake_file, self.repo_path)
            try:
                fetch_command = _find_dependency_fetch(content)
            except cmake_parser.error.CMakeParseError:
                self.log(
                    f"Unable to parse '{display_path}'; skipping it. "
                    f"See {_USE_FIND_PACKAGE_DOC} for more information."
                )
                continue

            if fetch_command:
                self.log(
                    f"The file '{display_path}' uses {fetch_command} to fetch dependencies. "
                    "Dependencies should be fetched via find_package instead. "
                    f"See {_USE_FIND_PACKAGE_DOC} for more information."
                )
                return False

        return True

    def fix(self):
        self.log(
            "Please fetch dependencies via find_package instead of FetchContent or ExternalProject. "
            f"See {_USE_FIND_PACKAGE_DOC} for more information."
        )
        return False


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
    FORCE, which keeps the user's value), and string()/list() calls that write
    to it, such as string(APPEND), string(REPLACE) or list(REMOVE_ITEM).

    Directory-level add_compile_options() / add_compile_definitions() are not
    checked yet.

    Not reported, because they don't override the user's settings:
    - toolchain files (files named like a toolchain, or used as toolchainFile /
      CMAKE_TOOLCHAIN_FILE in CMake presets) and the CMake files they include,
      unless project code (a CMakeLists.txt or a file it includes) includes
      them too,
    - defaults set only when the user gave none, i.e. inside
      if(NOT DEFINED <variable>), or if(NOT <variable>) for settings that are
      not booleans (for booleans it also runs when the user chose OFF).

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
    # Boolean settings: if(NOT <variable>) also runs when the user set them
    # OFF, so only if(NOT DEFINED <variable>) guards a default for them.
    _BOOLEAN_VARIABLE_RE = re.compile(
        r"^CMAKE_(?:CXX_STANDARD_REQUIRED|CXX_EXTENSIONS|POSITION_INDEPENDENT_CODE"
        r"|INTERPROCEDURAL_OPTIMIZATION(?:_[A-Z0-9_]+)?)$"
    )
    # Index of the output variable of string(<mode> ...) and
    # string(REGEX <mode> ...) calls.
    _STRING_OUTPUT_INDEX = {
        "APPEND": 1,
        "PREPEND": 1,
        "CONCAT": 1,
        "JOIN": 2,
        "TOLOWER": 2,
        "TOUPPER": 2,
        "STRIP": 2,
        "GENEX_STRIP": 2,
        "CONFIGURE": 2,
        "REPEAT": 3,
        "REPLACE": 3,
        "SUBSTRING": 4,
    }
    _STRING_REGEX_OUTPUT_INDEX = {"MATCH": 3, "MATCHALL": 3, "REPLACE": 4}
    # list(<mode> <list> ...) calls that modify <list> in place.
    _LIST_MODIFY_MODES = (
        "APPEND",
        "PREPEND",
        "INSERT",
        "REMOVE_ITEM",
        "REMOVE_AT",
        "REMOVE_DUPLICATES",
        "FILTER",
        "TRANSFORM",
        "REVERSE",
        "SORT",
        "POP_BACK",
        "POP_FRONT",
    )
    _TOOLCHAIN_NAME_RE = re.compile(r"toolchain", re.IGNORECASE)
    _PRESET_FILES = ("CMakePresets.json", "CMakeUserPresets.json")
    _LIST_DIR_PREFIX_RE = re.compile(r"^\$\{CMAKE_CURRENT_LIST_DIR\}/?")
    _TOP_DIR_PREFIX_RE = re.compile(
        r"^\$\{(?:sourceDir|CMAKE_SOURCE_DIR|PROJECT_SOURCE_DIR)\}/?"
    )
    _CURRENT_SOURCE_DIR_PREFIX_RE = re.compile(r"^\$\{CMAKE_CURRENT_SOURCE_DIR\}/?")
    # Fallback for files that cannot be parsed: a command starts a line, and
    # its arguments are quoted strings, parentheses or unquoted words; "#"
    # outside a quoted string starts a comment.
    _FALLBACK_COMMAND_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*\(")
    _FALLBACK_TOKEN_RE = re.compile(r'"(?:[^"\\]|\\.)*"|#.*|[()]|[^\s()"#]+')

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

    def _resolve(self, path, list_dir, source_dir, known):
        """
        Resolves a path from include() or a preset to a known repository-relative
        CMake file, or returns None.

        list_dir is the directory of the file being processed. Relative paths
        and ${CMAKE_CURRENT_SOURCE_DIR} refer to source_dir, the current source
        directory: the top-level one while a toolchain file runs, the directory
        of the CMakeLists.txt that (transitively) includes the file in project
        code.
        """
        if self._TOP_DIR_PREFIX_RE.match(path):
            candidates = [Path(self._TOP_DIR_PREFIX_RE.sub("", path))]
        elif self._CURRENT_SOURCE_DIR_PREFIX_RE.match(path):
            candidates = [source_dir / self._CURRENT_SOURCE_DIR_PREFIX_RE.sub("", path)]
        elif self._LIST_DIR_PREFIX_RE.match(path):
            candidates = [list_dir / self._LIST_DIR_PREFIX_RE.sub("", path)]
        else:
            # Also accept paths relative to the including file.
            candidates = [source_dir / path, list_dir / path]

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

    def _include_closure(self, roots, trees, known):
        """
        Returns the root files and the known CMake files they include,
        transitively. roots holds (file, source directory) pairs; an included
        file runs in the source directory of the file that includes it, so a
        file reached from several source directories is followed from each.
        """
        visited = set(roots)
        pending = sorted(roots)
        while pending:
            current, source_dir = pending.pop()
            for node in self._walk(trees.get(current)):
                if not isinstance(node, Include) or not node.args:
                    continue
                included = self._resolve(
                    node.args[0].value, current.parent, source_dir, known
                )
                if included is not None and (included, source_dir) not in visited:
                    visited.add((included, source_dir))
                    pending.append((included, source_dir))
        return {path for path, _ in visited}

    def _get_toolchain_files(self, cmake_files, trees):
        """
        Returns the files that only run as part of a toolchain: the toolchain
        files and the CMake files they include, minus anything project code
        (a CMakeLists.txt or a file it includes) also includes.
        """
        known = set(cmake_files)
        toolchains = {p for p in cmake_files if self._TOOLCHAIN_NAME_RE.search(p.name)}
        for path in self._get_preset_toolchain_paths():
            resolved = self._resolve(path, Path("."), Path("."), known)
            if resolved is not None:
                toolchains.add(resolved)

        project_roots = {
            (p, p.parent) for p in cmake_files if p.name == "CMakeLists.txt"
        }
        project_code = self._include_closure(project_roots, trees, known)
        toolchain_code = self._include_closure(
            {(p, Path(".")) for p in toolchains}, trees, known
        )
        return toolchain_code - project_code

    @classmethod
    def _get_default_guarded_variable(cls, if_args):
        """
        Returns <variable> for if(NOT DEFINED <variable>) and, unless <variable>
        is a boolean setting, if(NOT <variable>): their body only sets a
        default. Returns None otherwise.
        """
        values = [arg.value for arg in if_args or []]
        if (
            len(values) == 3
            and values[0].upper() == "NOT"
            and values[1].upper() == "DEFINED"
        ):
            return values[2]
        if (
            len(values) == 2
            and values[0].upper() == "NOT"
            and not cls._BOOLEAN_VARIABLE_RE.match(values[1])
        ):
            return values[1]
        return None

    @classmethod
    def _get_written_variable(cls, command, args):
        """
        Returns the variable that a string() or list() call writes, or None.
        """
        upper_args = [arg.upper() for arg in args]
        if command == "string" and upper_args:
            if upper_args[0] == "REGEX" and len(upper_args) > 1:
                index = cls._STRING_REGEX_OUTPUT_INDEX.get(upper_args[1])
            else:
                index = cls._STRING_OUTPUT_INDEX.get(upper_args[0])
            if index is not None and index < len(args):
                return args[index]
        if command == "list" and len(args) >= 2:
            if upper_args[0] not in cls._LIST_MODIFY_MODES:
                return None
            if upper_args[0] == "TRANSFORM" and "OUTPUT_VARIABLE" in upper_args:
                # The result goes to OUTPUT_VARIABLE; <list> is unchanged.
                index = upper_args.index("OUTPUT_VARIABLE") + 1
                return args[index] if index < len(args) else None
            return args[1]
        return None

    @classmethod
    def _get_overridden_variable_from_args(cls, command, args):
        """
        Returns the forbidden variable that a set(), string() or list() call
        with these arguments overrides, or None.
        """
        if command == "set":
            if not args or not cls._is_forbidden_variable(args[0]):
                return None
            upper_args = [arg.upper() for arg in args[1:]]
            if "CACHE" in upper_args and "FORCE" not in upper_args:
                # A cache entry without FORCE never replaces the user's value.
                return None
            return args[0]
        variable = cls._get_written_variable(command, args)
        if variable is not None and cls._is_forbidden_variable(variable):
            return variable
        return None

    @classmethod
    def _get_overridden_variable(cls, node):
        """
        Returns the forbidden variable that a set(), string() or list() node
        overrides, or None.
        """
        args = [arg.value for arg in node.args or []]
        if isinstance(node, Set):
            return cls._get_overridden_variable_from_args("set", args)
        return cls._get_overridden_variable_from_args(node.identifier.lower(), args)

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
        lines = content.splitlines()
        for index, line in enumerate(lines):
            match = cls._FALLBACK_COMMAND_RE.match(line)
            if not match or match.group(1).lower() not in ("set", "string", "list"):
                continue
            args = cls._get_fallback_args(lines, index, line[match.end() :])
            variable = cls._get_overridden_variable_from_args(
                match.group(1).lower(), args
            )
            if variable is not None:
                yield index + 1, variable

    @classmethod
    def _get_fallback_args(cls, lines, index, text):
        """
        Returns the arguments of the command that starts on lines[index], whose
        text after "(" is text. Arguments continue on the next lines until the
        closing parenthesis or a line that starts another command.
        """
        args = []
        depth = 0
        while True:
            for token in cls._FALLBACK_TOKEN_RE.findall(text):
                if token.startswith("#"):
                    break
                if token == "(":
                    depth += 1
                elif token == ")":
                    if depth == 0:
                        return args
                    depth -= 1
                else:
                    args.append(token[1:-1] if token.startswith('"') else token)
            index += 1
            if index >= len(lines) or cls._FALLBACK_COMMAND_RE.match(lines[index]):
                return args
            text = lines[index]

    def check(self):
        ignores = get_ignore_matcher(self.repo_info, rule_name=self.name)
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


@register_beman_standard_check("cmake.passive_targets")
class CMakePassiveTargetsCheck(BaseCheck):
    """
    [cmake.passive_targets]
    Requirement: External targets must not modify compilation flags of dependents.

    Unlike the other checks in this file, this one scans every CMake file in the
    repository (CMakeLists.txt and *.cmake, honoring ignored paths), not only the
    top-level CMakeLists.txt, so it extends BaseCheck instead of CMakeBaseCheck.

    Flagged, as the Beman Standard requires:
    - any target_compile_features() call;
    - target_compile_definitions() with PUBLIC or INTERFACE visibility.
    """

    _STANDARD_URL = "https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cmakepassive_targets"
    _PROPAGATING_SCOPES = frozenset({"PUBLIC", "INTERFACE"})

    def _read_cmake_files(self):
        """
        Returns {relative path: content} for the CMake files to check, or None if
        any of them cannot be read.
        """
        path_override = getattr(self, "path", None)
        if path_override is not None:
            path = Path(path_override)
            if not path.is_absolute():
                path = self.repo_path / path
            if not path.is_file():
                self.log(f"CMake file '{path}' does not exist or is not a file.")
                return None
            try:
                content = path.read_text(encoding="utf-8", errors="ignore")
            except OSError as exc:
                self.log(f"Unable to read CMake file '{path}': {exc}")
                return None
            rel_path = path
            try:
                rel_path = path.relative_to(self.repo_path)
            except ValueError:
                pass
            return {rel_path: content}

        ignores = get_ignore_matcher(self.repo_info, rule_name=self.name)
        result = {}
        for rel_path in get_cmake_files(self.repo_path, ignores=ignores):
            abs_path = self.repo_path / rel_path
            try:
                result[rel_path] = abs_path.read_text(encoding="utf-8", errors="ignore")
            except OSError as exc:
                self.log(f"Unable to read CMake file '{rel_path}': {exc}")
                return None
        return result

    def _find_violations(self, content):
        """
        Returns (line, message) for each violating command. Comments are skipped
        and command names are matched case-insensitively, as CMake does.
        """
        violations = []
        for node in cmake_parser.parser.parse_raw(content, skip_comments=True):
            if not isinstance(node, Command):
                continue
            identifier = node.identifier.lower()
            if identifier == "target_compile_features":
                violations.append(
                    (
                        node.line,
                        "target_compile_features must not be used because it modifies "
                        "the compilation environment of dependent targets.",
                    )
                )
            elif identifier == "target_compile_definitions" and any(
                # Comments inside a command stay in node.args as COMMENT tokens.
                arg.kind != "COMMENT" and arg.value in self._PROPAGATING_SCOPES
                for arg in node.args
            ):
                violations.append(
                    (
                        node.line,
                        "target_compile_definitions with PUBLIC or INTERFACE visibility "
                        "must not be used because definitions are propagated to "
                        "dependent targets.",
                    )
                )
        return violations

    def check(self):
        cmake_files = self._read_cmake_files()
        if cmake_files is None:
            return False

        all_passed = True
        for rel_path, content in cmake_files.items():
            display_path = normalize_path_for_display(
                self.repo_path / rel_path, self.repo_path
            )
            try:
                violations = self._find_violations(content)
            except cmake_parser.CMakeError as exc:
                self.log(f"{display_path}: unable to parse CMake file: {exc}")
                all_passed = False
                continue

            for line, message in violations:
                self.log(
                    f"{display_path}:{line}: {message} "
                    "Please update the CMake file according to the Beman Standard. "
                    f"See {self._STANDARD_URL} for more information."
                )
                all_passed = False

        return all_passed

    def fix(self):
        self.log(
            "beman-tidy cannot automatically fix cmake.passive_targets. "
            "Please remove target_compile_features and target_compile_definitions with "
            "PUBLIC or INTERFACE visibility from CMake files. "
            f"See {self._STANDARD_URL} for more information."
        )
        return False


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
        ignores = get_ignore_matcher(self.repo_info, rule_name=self.name)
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
        ignores = get_ignore_matcher(self.repo_info, rule_name=self.name)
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
