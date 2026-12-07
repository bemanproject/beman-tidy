#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

import pytest
import shutil
from pathlib import Path

from beman_tidy.lib.checks.beman_standard.cpp import (
    CppNamespaceCheck,
    CppExtensionIdentifiersCheck,
    CppMinStdVersionCheck,
    CppNoFlagForkingCheck,
)

test_data_prefix = Path("tests/lib/checks/beman_standard/cpp/namespace")
valid_prefix = test_data_prefix / "valid"
invalid_prefix = test_data_prefix / "invalid"

def test__cpp_namespace__valid(repo_info, beman_standard_check_config):
    repo_info["top_level"] = valid_prefix
    
    check = CppNamespaceCheck(repo_info, beman_standard_check_config)
    assert check.check() is True

def test__cpp_namespace__invalid(repo_info, beman_standard_check_config):
    repo_info["top_level"] = invalid_prefix
    
    check = CppNamespaceCheck(repo_info, beman_standard_check_config)
    assert check.check() is False

def test__cpp_namespace__fix_inplace(repo_info, beman_standard_check_config, tmp_path):
    for path in invalid_prefix.rglob('*'):
        if path.is_file():
            dest_path = tmp_path / path.relative_to(invalid_prefix)
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(path, dest_path)

    repo_info["top_level"] = tmp_path
    check = CppNamespaceCheck(repo_info, beman_standard_check_config)
    
    assert check.check() is False
    
    assert check.fix() is True
    
    assert check.check() is True


no_flag_forking_prefix = Path("tests/lib/checks/beman_standard/cpp/no_flag_forking")
no_flag_forking_valid_prefix = no_flag_forking_prefix / "valid"
no_flag_forking_invalid_prefix = no_flag_forking_prefix / "invalid"


def test__cpp_no_flag_forking__valid(repo_info, beman_standard_check_config):
    """
    Test that headers using config.hpp macros pass, that __cpp_* in comments, strings, tests/
    and in the library's own include/beman/<library>/config.hpp fallback is not flagged.
    """
    repo_info["top_level"] = no_flag_forking_valid_prefix

    check = CppNoFlagForkingCheck(repo_info, beman_standard_check_config)
    assert check.check() is True

    # The config.hpp exemption is per library: another library's config.hpp is not exempt.
    repo_info["short_name"] = "other_library"
    check = CppNoFlagForkingCheck(repo_info, beman_standard_check_config)
    assert check.check() is False


@pytest.mark.parametrize(
    "case, expected_violations",
    [
        # #if defined(__cpp_...), #elif defined(__cpp_...), #if __cpp_... >= N: all reported
        (
            "defined",
            [
                (6, "__cpp_explicit_this_parameter"),
                (8, "__cpp_concepts"),
                (11, "__cpp_lib_format"),
            ],
        ),
        ("elif_bare", [(8, "__cpp_concepts")]),  # #elif __cpp_...
        ("ifdef", [(3, "__cpp_lib_execution")]),  # #ifdef __cpp_...
        ("ifndef", [(3, "__cpp_lib_jthread")]),  # #ifndef __cpp_...
        ("elifdef", [(5, "__cpp_lib_ranges")]),  # #elifdef __cpp_... (C++23)
        ("compound", [(3, "__cpp_lib_ranges")]),  # #if __cplusplus >= N && __cpp_... // comment
        ("continuation", [(3, "__cpp_lib_ranges")]),  # __cpp_... on a continuation line
        ("splice_in_token", [(3, "__cpp_concepts")]),  # splice inside the macro name
        ("comment_before_directive", [(3, "__cpp_concepts")]),  # /* ... */ #if __cpp_...
        ("multiline_comment_in_directive", [(3, "__cpp_lib_ranges")]),  # comment spans lines
        ("indented", [(4, "__cpp_concepts")]),  # indented directive with space after '#'
        ("detail_config", [(4, "__cpp_lib_three_way_comparison")]),  # nested config.hpp
        ("example", [(3, "__cpp_lib_print")]),  # examples/ are in scope
    ],
)
def test__cpp_no_flag_forking__invalid(
    repo_info, beman_standard_check_config, case, expected_violations
):
    """
    Test that each way of using a __cpp_* feature test macro in a preprocessor conditional fails,
    and that every offending directive is reported with its line number.
    """
    case_prefix = no_flag_forking_invalid_prefix / case
    repo_info["top_level"] = case_prefix

    check = CppNoFlagForkingCheck(repo_info, beman_standard_check_config)
    assert check.check() is False

    (relative_path,) = [p.relative_to(case_prefix) for p in case_prefix.rglob("*") if p.is_file()]
    file_check = CppNoFlagForkingCheck.CppNoFlagForkingCheckImpl(
        repo_info, beman_standard_check_config, relative_path
    )
    assert file_check._find_violations() == expected_violations


@pytest.mark.skip(reason="not implemented")
def test__cpp_no_flag_forking__fix_inplace(repo_info, beman_standard_check_config):
    pass


def test__cpp_extension_identifiers__is_always_skipped(repo_info, beman_standard_check_config):
    """
    Test that cpp.extension_identifiers is always skipped.
    """
    assert CppExtensionIdentifiersCheck(repo_info, beman_standard_check_config).should_skip()


min_std_version_prefix = Path("tests/lib/checks/beman_standard/cpp/min_std_version")
min_std_version_valid_prefix = min_std_version_prefix / "valid"
min_std_version_invalid_prefix = min_std_version_prefix / "invalid"


def test__cpp_min_std_version__valid(repo_info, beman_standard_check_config):
    for repo_path in (
        min_std_version_valid_prefix / "repo-v1",
        min_std_version_valid_prefix / "repo-cpp29",
    ):
        repo_info["top_level"] = repo_path
        check = CppMinStdVersionCheck(repo_info, beman_standard_check_config)
        assert check.check() is True


def test__cpp_min_std_version__invalid(repo_info, beman_standard_check_config):
    repo_info["top_level"] = min_std_version_invalid_prefix / "repo-v1"

    check = CppMinStdVersionCheck(repo_info, beman_standard_check_config)
    assert check.check() is False


@pytest.mark.skip(reason="not implemented")
def test__cpp_min_std_version__fix_inplace(repo_info, beman_standard_check_config):
    """
    Test that the fix method corrects an invalid README.md minimum C++ standard.
    Note: Skipping this test as it is not implemented.
    """
    pass
