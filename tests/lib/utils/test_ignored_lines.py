#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

import re
from pathlib import Path

import pytest

from beman_tidy.lib.checks.beman_standard.cmake import (
    CMakeImplicitDefaultsCheck,
    CMakePassiveProjectsCheck,
    CMakePassiveTargetsCheck,
)
from beman_tidy.lib.checks.beman_standard.cpp import CppNoFlagForkingCheck
from beman_tidy.lib.checks.beman_standard.file import FileCopyrightCheck
from beman_tidy.lib.utils.ignored_lines import get_ignored_lines, restore_ignored_lines, strip_ignored_lines

SPDX = "// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception\n"
LIBRARY = "add_library(beman.exemplar STATIC)\n"
NESTED_BLOCKS = """\
if(BUILD_TESTS)
    foreach(test ${TESTS})
        add_test(
            ${test})
    endforeach()
else()
    message("No tests")
endif()
"""


@pytest.mark.parametrize("ignored_paths", [["{file}:2"], ["{file}", "!{file}:1", "!{file}:3"]])
@pytest.mark.parametrize(
    "check_class, file_name, first_line, violation",
    [
        (CppNoFlagForkingCheck, "a.hpp", SPDX, "#ifdef __cpp_concepts\n"),
        (FileCopyrightCheck, "a.hpp", SPDX, "// Copyright Somebody\n"),
        (CMakePassiveProjectsCheck, "CMakeLists.txt", LIBRARY, "set(CMAKE_CXX_STANDARD 20)\n"),
        (CMakePassiveTargetsCheck, "CMakeLists.txt", LIBRARY, "target_compile_features(beman.exemplar PUBLIC cxx_std_20)\n"),
        (CMakeImplicitDefaultsCheck, "CMakeLists.txt", LIBRARY, "install(TARGETS beman.exemplar ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR})\n"),
    ],
)
def test_rules_skip_ignored_lines(
    repo_info, beman_standard_check_config, tmp_path, check_class, file_name, first_line, violation, ignored_paths
):
    """Test that a rule accepts a violation on an ignored line, still finds one on a checked line, and keeps the ignored line in its fix."""
    repo_info["top_level"] = tmp_path
    repo_info["config"] = {"ignored_paths": [entry.format(file=file_name) for entry in ignored_paths]}
    path = tmp_path / file_name

    path.write_text(first_line + violation)
    assert check_class(repo_info, beman_standard_check_config).check() is True

    path.write_text(first_line + violation + violation)
    check = check_class(repo_info, beman_standard_check_config)
    assert check.check() is False

    check.fix()
    assert path.read_text().startswith(first_line + violation)


@pytest.mark.parametrize("line, ignored_lines", [(1, {1, 6, 8}), (5, {2, 5}), (6, {1, 6, 8}), (3, {3, 4}), (7, {7})])
def test_ignored_lines_of_cmake_commands(line, ignored_lines):
    """Test that a CMake command is ignored as a whole, together with the other commands around the same block."""
    path = Path("CMakeLists.txt")
    repo_info = {"config": {"ignored_paths": [f"{path}:{line}"], "use_gitignore": False}}
    assert get_ignored_lines(repo_info, path, NESTED_BLOCKS) == ignored_lines


def test_restore_ignored_lines():
    """Test that the ignored lines, here the digits, stay in place when a fix adds and removes lines around them."""
    text = "\n".join("a1234x5678bx123456")
    fixed_text = "\n".join("ac12345678b123456")
    assert restore_ignored_lines(Path("a.hpp"), text, re.sub(r"\d", "", text), re.sub(r"\d", "", fixed_text)) == fixed_text


@pytest.mark.parametrize(
    "file_name, text, ignored_lines",
    [
        ("a.hpp", "int a;\n// beman-tidy off\nint b;\n// beman-tidy on\nint c;\n", {2, 3, 4}),
        ("a.hpp", "int a;\n// beman-tidy off\nint b;\nint c;\n", {2, 3, 4}),
        ("CMakeLists.txt", "if(A)\n    # beman-tidy off\n    b()\n    # beman-tidy on\nendif()\n", {2, 3, 4}),
        ("a.hpp", "int a; // beman-tidy off: reason\nint b;\n\nint c; // beman-tidy on: reason\nint d;\n", {2, 3, 4}),
        ("CMakeLists.txt", "a() # beman-tidy off\nb()\nc() # beman-tidy on\nd()\n", {2, 3}),
        ("a.hpp", "int a;\nint b;\n", set()),
        ("a.hpp", 'auto a = R"(\n// beman-tidy off\n)";\n/*\n// beman-tidy off\n*/\n', set()),
        ("README.md", "# beman-tidy off\n", set()),
    ],
)
def test_off_on_comments_ignore_lines(repo_info, file_name, text, ignored_lines):
    """Test that the lines from 'beman-tidy off' to 'beman-tidy on', or to the end of the file, are ignored."""
    assert get_ignored_lines(repo_info, Path(file_name), text) == ignored_lines


def test_off_on_comments_ignore_parts_of_lines(repo_info):
    """Test that only the code between the comments is ignored, and that it stays when a fix changes the line around it."""
    path = Path("a.hpp")
    ignored_part = "/* beman-tidy off */ int b; /* beman-tidy on */"
    text = f"int a;{ignored_part}int c;\nint d;\n"
    stripped_text = strip_ignored_lines(repo_info, path, text)
    assert stripped_text == "int a; int c;\nint d;\n"
    assert restore_ignored_lines(path, text, stripped_text, stripped_text) == text
    assert restore_ignored_lines(path, text, stripped_text, "int d;\n") == f"{ignored_part}\nint d;\n"


def test_rules_skip_lines_between_comments(repo_info, beman_standard_check_config, tmp_path):
    """Test that a rule accepts a violation between the comments, finds one after them, and fixes only that one."""
    violation = "// Copyright Somebody\n"
    accepted = f"{SPDX}// beman-tidy off\n{violation}// beman-tidy on\n"
    repo_info["top_level"] = tmp_path
    path = tmp_path / "a.hpp"

    path.write_text(accepted)
    assert FileCopyrightCheck(repo_info, beman_standard_check_config).check() is True

    path.write_text(accepted + violation)
    check = FileCopyrightCheck(repo_info, beman_standard_check_config)
    assert check.check() is False

    check.fix()
    assert path.read_text() == accepted
