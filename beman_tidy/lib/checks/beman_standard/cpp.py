#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

import re
from pathlib import Path
from beman_tidy.lib.checks.base.base_check import BaseCheck
from beman_tidy.lib.checks.base.file_base_check import FileBaseCheck, BatchFileBaseCheck
from beman_tidy.lib.checks.beman_standard.readme import ReadmeBaseCheck
from beman_tidy.lib.checks.system.registry import register_beman_standard_check
from beman_tidy.lib.utils.file import get_beman_include_headers, get_non_test_cpp_files
from beman_tidy.lib.utils.string import normalize_path_for_display


_RAW_STRING_START_RE = re.compile(r'(?:u8|u|U|L)?R"([^ ()\\\t\v\f\r\n]{0,16})\(')
_IDENTIFIER_CHAR_RE = re.compile(r"[A-Za-z0-9_]")
_PP_NUMBER_CHAR_RE = re.compile(r"[A-Za-z0-9_.']")


def _splice_end(text, pos):
    """
    If a backslash-newline line splice starts at pos, returns the position after it, else None.
    Whitespace between the backslash and the newline is tolerated, as compilers do.
    """
    if text[pos] != "\\":
        return None
    end = pos + 1
    while end < len(text) and text[end] in " \t\r":
        end += 1
    if end < len(text) and text[end] == "\n":
        return end + 1
    return None


def _is_digit_separator(text, pos):
    """
    Returns True if the quote at pos is a C++14 digit separator (as in 1'000), not a character literal.
    """
    start = pos
    while start > 0 and _PP_NUMBER_CHAR_RE.match(text[start - 1]):
        start -= 1
    token = text[start:pos]
    return token[:1].isdigit() or (token[:1] == "." and token[1:2].isdigit())


def preprocessor_logical_lines(text):
    """
    Splits C++ source into the logical lines the preprocessor sees (translation phases 1-3):
    backslash-newline splices are removed without adding whitespace, each comment becomes a
    single space (a multi-line block comment does not end the logical line), and the contents
    of string, character and raw string literals are dropped.

    Returns a list of (first_physical_line_number, logical_line_text), with 1-based line numbers.
    """
    logical_lines = []
    current = []
    line_number = 1
    start_line_number = 1
    pos = 0
    length = len(text)

    while pos < length:
        splice_end = _splice_end(text, pos)
        if splice_end is not None:
            pos = splice_end
            line_number += 1
            continue

        char = text[pos]
        if char == "\n":
            logical_lines.append((start_line_number, "".join(current)))
            current = []
            pos += 1
            line_number += 1
            start_line_number = line_number
            continue

        if text.startswith("//", pos):
            pos += 2
            while pos < length:
                splice_end = _splice_end(text, pos)
                if splice_end is not None:
                    pos = splice_end
                    line_number += 1
                elif text[pos] == "\n":
                    break
                else:
                    pos += 1
            current.append(" ")
            continue

        if text.startswith("/*", pos):
            end = text.find("*/", pos + 2)
            end = length if end == -1 else end + 2
            line_number += text.count("\n", pos, end)
            current.append(" ")
            pos = end
            continue

        raw_string = _RAW_STRING_START_RE.match(text, pos)
        if raw_string and (pos == 0 or not _IDENTIFIER_CHAR_RE.match(text[pos - 1])):
            terminator = ")" + raw_string.group(1) + '"'
            end = text.find(terminator, raw_string.end())
            end = length if end == -1 else end + len(terminator)
            line_number += text.count("\n", pos, end)
            current.append('""')
            pos = end
            continue

        if char == '"' or (char == "'" and not _is_digit_separator(text, pos)):
            pos += 1
            while pos < length:
                splice_end = _splice_end(text, pos)
                if splice_end is not None:
                    pos = splice_end
                    line_number += 1
                elif text[pos] == "\\":
                    pos += 2
                elif text[pos] == char:
                    pos += 1
                    break
                elif text[pos] == "\n":
                    break  # unterminated literal: stop at the end of the line
                else:
                    pos += 1
            current.append(char * 2)
            continue

        current.append(char)
        pos += 1

    logical_lines.append((start_line_number, "".join(current)))
    return logical_lines


@register_beman_standard_check("cpp.namespace")
class CppNamespaceCheck(BatchFileBaseCheck):
    """
    [cpp.namespace]
    Recommendation: Headers in include/beman/<short_name>/ should export entities in the beman::<short_name> namespace.
    """

    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config)
        self.file_check_class = self.CppNamespaceCheckImpl
        self.file_path_generator = get_beman_include_headers

    class CppNamespaceCheckImpl(FileBaseCheck):
        """
        Implementation of the "cpp.namespace" check for a single file.
        """
        def __init__(self, repo_info, beman_standard_check_config, relative_path):
            super().__init__(repo_info, beman_standard_check_config, relative_path, name="cpp.namespace")
            self.short_name = ""

        @staticmethod
        def _get_code_body_indices(lines):
            """
            Finds the start and end indices of the main code body, excluding headers and footers.
            """
            start_index = 0
            for i, line in enumerate(lines):
                if line.strip().startswith(('#include', '#define')):
                    start_index = i + 1
            
            end_index = len(lines)
            for i in range(len(lines) - 1, -1, -1):
                if lines[i].strip().startswith('#endif'):
                    end_index = i
                    break
            return start_index, end_index

        def check(self):
            parts = self.path.parts
            include_index = parts.index('include')
            self.short_name = parts[include_index + 2]
            lines = self.read_lines()
            
            code_start_index, code_end_index = self._get_code_body_indices(lines)
            
            has_actual_code = False
            for i in range(code_start_index, code_end_index):
                line = lines[i].strip()
                if line and not line.startswith('//') and not line.startswith('#'):
                    has_actual_code = True
                    break
            
            if not has_actual_code:
                return True

            # Pattern to match either "namespace beman::my_lib" or "namespace beman { ... namespace my_lib"
            pattern = re.compile(
                r"namespace\s+beman\s*::\s*" + re.escape(self.short_name) +
                r"|namespace\s+beman\s*\{\s*\n\s*namespace\s+" + re.escape(self.short_name)
            )

            content = "".join(lines)
            if not pattern.search(content):
                self.log(f"File does not contain the expected namespace 'beman::{self.short_name}'.")
                return False

            return True

        def fix(self):
            parts = self.path.parts
            include_index = parts.index('include')
            self.short_name = parts[include_index + 2]
            lines = self.read_lines()
            
            insert_line, close_line = self._get_code_body_indices(lines)
                    
            new_lines = lines[:insert_line]
            # blank line for style
            if insert_line > 0 and lines[insert_line-1].strip():
                 new_lines.append("")
            
            new_lines.append(f"namespace beman::{self.short_name} {{")
            new_lines.extend(lines[insert_line:close_line])
            new_lines.append(f"}} // namespace beman::{self.short_name}")
            
            # blank line for style
            if close_line < len(lines) and lines[close_line].strip():
                 new_lines.append("")

            new_lines.extend(lines[close_line:])

            self.write_lines(new_lines)
            return True


@register_beman_standard_check("cpp.no_flag_forking")
class CppNoFlagForkingCheck(BatchFileBaseCheck):
    """
    [cpp.no_flag_forking]
    Requirement: C++ preprocessing must produce identical output regardless of compiler flags.
    Feature test macros such as __cpp_* must not be used directly in preprocessor conditionals.

    The library's own include/beman/<short_name>/config.hpp is exempt: the Beman Standard
    designates it as the place that wraps config_generated.hpp and provides fallback
    defaults for users who vendor the include/ directory.
    """

    # #if, #elif, #ifdef, #ifndef, #elifdef, #elifndef (C++23)
    _CONDITIONAL_DIRECTIVE_RE = re.compile(r"^\s*#\s*(?:if|elif|ifdef|ifndef|elifdef|elifndef)\b")
    _FEATURE_TEST_MACRO_RE = re.compile(r"\b__cpp_\w+")

    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config)
        self.file_check_class = self.CppNoFlagForkingCheckImpl
        self.file_path_generator = get_non_test_cpp_files

    class CppNoFlagForkingCheckImpl(FileBaseCheck):
        """
        Implementation of the "cpp.no_flag_forking" check for a single file.
        """

        def __init__(self, repo_info, beman_standard_check_config, relative_path):
            super().__init__(
                repo_info, beman_standard_check_config, relative_path, name="cpp.no_flag_forking"
            )

        def _is_config_header(self):
            return self.relative_path == Path("include") / "beman" / self.short_name / "config.hpp"

        def _find_violations(self):
            """
            Returns a list of (line_number, macro) for each conditional directive that uses a
            __cpp_* feature test macro, where line_number is the directive's first physical line.
            """
            outer = CppNoFlagForkingCheck
            violations = []
            for line_number, logical_line in preprocessor_logical_lines(self.read()):
                if not outer._CONDITIONAL_DIRECTIVE_RE.match(logical_line):
                    continue
                match = outer._FEATURE_TEST_MACRO_RE.search(logical_line)
                if match:
                    violations.append((line_number, match.group(0)))
            return violations

        def check(self):
            if self._is_config_header():
                return True

            display_path = normalize_path_for_display(self.path, self.repo_path)
            violations = self._find_violations()
            for line_number, macro in violations:
                self.log(
                    f"Direct use of compiler feature-test macro {macro} in {display_path} at line {line_number}. "
                    f"Use CMake-detected config.hpp macros instead of __cpp_* in preprocessor conditionals. "
                    f"See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cppno_flag_forking"
                )
            return not violations

        def fix(self):
            display_path = normalize_path_for_display(self.path, self.repo_path)
            self.log(
                f"Please manually replace __cpp_* feature-test macros in {display_path} with "
                f"CMake-detected config.hpp macros. "
                f"See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cppno_flag_forking"
            )
            return False


@register_beman_standard_check("cpp.min_std_version")
class CppMinStdVersionCheck(ReadmeBaseCheck):
    """
    [cpp.min_std_version]
    Recommendation: README.md should prominently display the minimum supported C++ standard.
    """

    _MIN_STD_VERSION_RE = re.compile(
        r"C\+\+(?:1[789]|2\d)\s+standard",
        re.IGNORECASE,
    )

    def check(self):
        content = self.read()
        if self._MIN_STD_VERSION_RE.search(content):
            return True

        display_path = normalize_path_for_display(self.path, self.repo_path)
        self.log(
            f"The file '{display_path}' does not prominently display the minimum supported "
            "C++ standard (e.g. 'C++20 standard'). "
            "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cppmin_std_version."
        )
        return False

    def fix(self):
        self.log(
            "beman-tidy cannot fix this issue. Add the minimum supported C++ standard to README.md. "
            "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cppmin_std_version."
        )
        return False


@register_beman_standard_check("cpp.extension_identifiers")
class CppExtensionIdentifiersCheck(BaseCheck):
    def __init__(self, repo_info, beman_standard_check_config):
        super().__init__(repo_info, beman_standard_check_config)

    def should_skip(self):
        self.log(
            "beman-tidy cannot actually check cpp.extension_identifiers. Please ensure that extension identifiers are prefixed with 'ext_'. "
            "See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#cppextension_identifiers for more information."
        )
        return True
