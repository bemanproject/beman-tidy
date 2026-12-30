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
from beman_tidy.lib.utils.ignored_lines import get_ignored_lines, restore_ignored_lines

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
    assert restore_ignored_lines(text, re.sub(r"\d", "", text), re.sub(r"\d", "", fixed_text)) == fixed_text
