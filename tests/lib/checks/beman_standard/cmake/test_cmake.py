#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

import pytest
from pathlib import Path

from tests.utils.path_runners import (
    run_check_for_each_path,
)

# Actual tested checks.
from beman_tidy.lib.checks.beman_standard.cmake import (
    CMakeDefaultCheck,
    CMakeProjectNameCheck,
    CMakeLibraryNameCheck,
    CMakeLibraryAliasCheck,
    CMakeTargetNamesCheck,
    CMakeSkipTestsCheck,
    CMakeSkipExamplesCheck,
    CMakePassiveTargetsCheck,
)

test_data_prefix = "tests/lib/checks/beman_standard/cmake/data"
valid_prefix = f"{test_data_prefix}/valid"
invalid_prefix = f"{test_data_prefix}/invalid"


def test__cmake_default__valid(repo_info, beman_standard_check_config):
    """
    Test that a valid CMakeLists.txt file passes the cmake.default check.
    """
    valid_cmake_paths = [
        # CMakeLists.txt from beman.exemplar
        Path(f"{valid_prefix}/valid-default-v1.txt"),
    ]

    run_check_for_each_path(
        True,
        valid_cmake_paths,
        CMakeDefaultCheck,
        repo_info,
        beman_standard_check_config,
    )


def test__cmake_default__invalid(repo_info, beman_standard_check_config):
    """
    Test that an invalid CMakeLists.txt file fails the cmake.default check.
    """
    invalid_cmake_paths = [
        # CMakeLists.txt with library behind OFF option
        Path(f"{invalid_prefix}/invalid-default-v1.txt"),
        # CMakeLists.txt with library only inside if()
        Path(f"{invalid_prefix}/invalid-default-v2.txt"),
    ]

    run_check_for_each_path(
        False,
        invalid_cmake_paths,
        CMakeDefaultCheck,
        repo_info,
        beman_standard_check_config,
    )


@pytest.mark.skip(reason="not implemented")
def test__cmake_default__fix_inplace(repo_info, beman_standard_check_config):
    """
    Test that the fix method corrects an invalid CMakeLists.txt file.
    Note: Skipping this test as it is not implemented.
    """
    pass


def test__cmake_project_name__valid(repo_info, beman_standard_check_config):
    """
    Test that a valid CMakeLists.txt file passes the cmake.project_name check.
    """
    valid_cmake_paths = [
        # CMakeLists.txt from beman.exemplar
        Path(f"{valid_prefix}/CMakeLists-v1.txt"),
    ]

    run_check_for_each_path(
        True,
        valid_cmake_paths,
        CMakeProjectNameCheck,
        repo_info,
        beman_standard_check_config,
    )


def test__cmake_project_name__invalid(repo_info, beman_standard_check_config):
    """
    Test that an invalid CMakeLists.txt file fails the cmake.project_name check.
    """
    invalid_cmake_paths = [
        # CMakeLists.txt missing project name
        Path(f"{invalid_prefix}/invalid-project_name-v1.txt"),
        # CMakeLists.txt with invalid project name
        Path(f"{invalid_prefix}/invalid-project_name-v2.txt"),
        # CMakeLists.txt with another invalid project name
        Path(f"{invalid_prefix}/invalid-project_name-v3.txt"),
    ]

    run_check_for_each_path(
        False,
        invalid_cmake_paths,
        CMakeProjectNameCheck,
        repo_info,
        beman_standard_check_config,
    )


@pytest.mark.skip(reason="not implemented")
def test__cmake_project_name__fix_inplace(repo_info, beman_standard_check_config):
    """
    Test that the fix method corrects an invalid CMakeLists.txt file.
    Note: Skipping this test as it is not implemented.
    """
    pass


def test__cmake_library_name__valid(repo_info, beman_standard_check_config):
    """
    Test that a valid CMakeLists.txt file passes the cmake.library_name check.
    """
    valid_cmake_paths = [
        # CMakeLists.txt from beman.exemplar
        Path(f"{valid_prefix}/CMakeLists-v1.txt"),
    ]

    run_check_for_each_path(
        True,
        valid_cmake_paths,
        CMakeLibraryNameCheck,
        repo_info,
        beman_standard_check_config,
    )


def test__cmake_library_name__invalid(repo_info, beman_standard_check_config):
    """
    Test that an invalid CMakeLists.txt file fails the cmake.library_name check.
    """
    invalid_cmake_paths = [
        # CMakeLists.txt missing library target name
        Path(f"{invalid_prefix}/invalid-library_name-v1.txt"),
        # CMakeLists.txt with invalid library target name
        Path(f"{invalid_prefix}/invalid-library_name-v2.txt"),
        # CMakeLists.txt with another invalid library target name
        Path(f"{invalid_prefix}/invalid-library_name-v3.txt"),
    ]

    run_check_for_each_path(
        False,
        invalid_cmake_paths,
        CMakeLibraryNameCheck,
        repo_info,
        beman_standard_check_config,
    )


@pytest.mark.skip(reason="not implemented")
def test__cmake_library_name__fix_inplace(repo_info, beman_standard_check_config):
    """
    Test that the fix method corrects an invalid CMakeLists.txt file.
    Note: Skipping this test as it is not implemented.
    """
    pass


def test__cmake_library_alias__valid(repo_info, beman_standard_check_config):
    """
    Test that a valid CMakeLists.txt file passes the cmake.library_alias check.
    """
    valid_cmake_paths = [
        # CMakeLists.txt from beman.exemplar
        Path(f"{valid_prefix}/CMakeLists-v1.txt"),
    ]

    run_check_for_each_path(
        True,
        valid_cmake_paths,
        CMakeLibraryAliasCheck,
        repo_info,
        beman_standard_check_config,
    )


def test__cmake_library_alias__invalid(repo_info, beman_standard_check_config):
    """
    Test that an invalid CMakeLists.txt file fails the cmake.library_alias check.
    """
    invalid_cmake_paths = [
        # CMakeLists.txt missing library alias
        Path(f"{invalid_prefix}/invalid-library_alias-v1.txt"),
        # CMakeLists.txt with invalid library alias
        Path(f"{invalid_prefix}/invalid-library_alias-v2.txt"),
        # CMakeLists.txt with another invalid library alias
        Path(f"{invalid_prefix}/invalid-library_alias-v3.txt"),
    ]

    run_check_for_each_path(
        False,
        invalid_cmake_paths,
        CMakeLibraryAliasCheck,
        repo_info,
        beman_standard_check_config,
    )


@pytest.mark.skip(reason="not implemented")
def test__cmake_library_alias__fix_inplace(repo_info, beman_standard_check_config):
    """
    Test that the fix method corrects an invalid CMakeLists.txt file.
    Note: Skipping this test as it is not implemented.
    """
    pass


def test__cmake_target_names__valid(repo_info, beman_standard_check_config):
    """
    Test that a valid CMakeLists.txt file passes the cmake.target_names check.
    """
    valid_cmake_paths = [
        # CMakeLists.txt from beman.exemplar
        Path(f"{valid_prefix}/CMakeLists-v1.txt"),
    ]

    run_check_for_each_path(
        True,
        valid_cmake_paths,
        CMakeTargetNamesCheck,
        repo_info,
        beman_standard_check_config,
    )


def test__cmake_target_names__invalid(repo_info, beman_standard_check_config):
    """
    Test that an invalid CMakeLists.txt file fails the cmake.target_names check.
    """
    invalid_cmake_paths = [
        # CMakeLists.txt with invalid 'add_library' target name
        Path(f"{invalid_prefix}/invalid-target_names-v1.txt"),
        # CMakeLists.txt with invalid 'add_executable' target name
        Path(f"{invalid_prefix}/invalid-target_names-v2.txt"),
        # CMakeLists.txt with multiple invalid target names
        Path(f"{invalid_prefix}/invalid-target_names-v3.txt"),
    ]

    run_check_for_each_path(
        False,
        invalid_cmake_paths,
        CMakeTargetNamesCheck,
        repo_info,
        beman_standard_check_config,
    )


@pytest.mark.skip(reason="not implemented")
def test__cmake_target_names__fix_inplace(repo_info, beman_standard_check_config):
    """
    Test that the fix method corrects an invalid CMakeLists.txt file.
    Note: Skipping this test as it is not implemented.
    """
    pass


def test__cmake_skip_tests__valid(repo_info, beman_standard_check_config):
    """
    Test that a valid CMakeLists.txt file passes the cmake.skip_tests check.
    """
    valid_cmake_paths = [
        # CMakeLists.txt from beman.exemplar
        Path(f"{valid_prefix}/CMakeLists-v1.txt"),
    ]

    run_check_for_each_path(
        True,
        valid_cmake_paths,
        CMakeSkipTestsCheck,
        repo_info,
        beman_standard_check_config,
    )


def test__cmake_skip_tests__invalid(repo_info, beman_standard_check_config):
    """
    Test that an invalid CMakeLists.txt file fails the cmake.skip_tests check.
    """
    invalid_cmake_paths = [
        # CMakeLists.txt missing BEMAN_EXEMPLAR_BUILD_TESTS option
        Path(f"{invalid_prefix}/invalid-skip_tests-v1.txt"),
        # CMakeLists.txt with wrong option default
        Path(f"{invalid_prefix}/invalid-skip_tests-v2.txt"),
        # CMakeLists.txt without if(BEMAN_EXEMPLAR_BUILD_TESTS) guard
        Path(f"{invalid_prefix}/invalid-skip_tests-v3.txt"),
        # CMakeLists.txt with guarded and unguarded add_subdirectory(tests...)
        Path(f"{invalid_prefix}/invalid-skip_tests-v4.txt"),
    ]

    run_check_for_each_path(
        False,
        invalid_cmake_paths,
        CMakeSkipTestsCheck,
        repo_info,
        beman_standard_check_config,
    )


@pytest.mark.skip(reason="not implemented")
def test__cmake_skip_tests__fix_inplace(repo_info, beman_standard_check_config):
    """
    Test that the fix method corrects an invalid CMakeLists.txt file.
    Note: Skipping this test as it is not implemented.
    """
    pass


def test__cmake_skip_examples__valid(repo_info, beman_standard_check_config):
    """
    Test that a valid CMakeLists.txt file passes the cmake.skip_examples check.
    """
    valid_cmake_paths = [
        Path(f"{valid_prefix}/CMakeLists-v1.txt"),
    ]

    run_check_for_each_path(
        True,
        valid_cmake_paths,
        CMakeSkipExamplesCheck,
        repo_info,
        beman_standard_check_config,
    )


def test__cmake_skip_examples__invalid(repo_info, beman_standard_check_config):
    """
    Test that an invalid CMakeLists.txt file fails the cmake.skip_examples check.
    """
    invalid_cmake_paths = [
        Path(f"{invalid_prefix}/invalid-skip_examples-v1.txt"),
        Path(f"{invalid_prefix}/invalid-skip_examples-v2.txt"),
        Path(f"{invalid_prefix}/invalid-skip_examples-v3.txt"),
        Path(f"{invalid_prefix}/invalid-skip_examples-v4.txt"),
    ]

    run_check_for_each_path(
        False,
        invalid_cmake_paths,
        CMakeSkipExamplesCheck,
        repo_info,
        beman_standard_check_config,
    )


@pytest.mark.skip(reason="not implemented")
def test__cmake_skip_examples__fix_inplace(repo_info, beman_standard_check_config):
    """
    Test that the fix method corrects an invalid CMakeLists.txt file.
    Note: Skipping this test as it is not implemented.
    """
    pass


def test__cmake_passive_targets__valid(repo_info, beman_standard_check_config):
    """
    Test that valid CMake files pass the cmake.passive_targets check.
    """
    valid_cmake_paths = [
        # CMakeLists.txt from beman.exemplar
        Path(f"{valid_prefix}/CMakeLists-v1.txt"),
        # target_compile_definitions with PRIVATE visibility only
        Path(f"{valid_prefix}/valid-passive_targets-v1.txt"),
        # commented-out calls, a look-alike helper, PRIVATE values with '(', 'PUBLIC' or '#'
        Path(f"{valid_prefix}/valid-passive_targets-v2.txt"),
        # repository scan: violations under the ignored build/ directory are skipped
        Path(f"{valid_prefix}/repo-passive_targets-v1"),
    ]

    run_check_for_each_path(
        True,
        valid_cmake_paths,
        CMakePassiveTargetsCheck,
        repo_info,
        beman_standard_check_config,
    )


def test__cmake_passive_targets__invalid(
    repo_info, beman_standard_check_config, tmp_path
):
    """
    Test that invalid CMake files fail the cmake.passive_targets check.
    """
    invalid_cmake_paths = [
        # target_compile_features
        Path(f"{invalid_prefix}/invalid-passive_targets-v1.txt"),
        # target_compile_definitions with PUBLIC visibility
        Path(f"{invalid_prefix}/invalid-passive_targets-v2.txt"),
        # upper-case TARGET_COMPILE_FEATURES inside if()
        Path(f"{invalid_prefix}/invalid-passive_targets-v3.txt"),
        # INTERFACE after a PRIVATE value with parentheses
        Path(f"{invalid_prefix}/invalid-passive_targets-v4.txt"),
        # file that cannot be parsed
        Path(f"{invalid_prefix}/invalid-passive_targets-v5.txt"),
        # PUBLIC after a quoted value with an unbalanced ')'
        Path(f"{invalid_prefix}/invalid-passive_targets-v6.txt"),
        # PUBLIC after a quoted value containing '#'
        Path(f"{invalid_prefix}/invalid-passive_targets-v7.txt"),
        # PUBLIC after an inline comment
        Path(f"{invalid_prefix}/invalid-passive_targets-v8.txt"),
        # repository scan: violation in a nested tests/CMakeLists.txt
        Path(f"{invalid_prefix}/repo-passive_targets-v1"),
    ]

    run_check_for_each_path(
        False,
        invalid_cmake_paths,
        CMakePassiveTargetsCheck,
        repo_info,
        beman_standard_check_config,
    )

    # A missing file must fail the check instead of silently falling back to a
    # repository-wide scan (an empty repository would pass that scan).
    empty_repo_info = dict(repo_info, top_level=tmp_path)
    check_instance = CMakePassiveTargetsCheck(
        empty_repo_info, beman_standard_check_config
    )
    check_instance.path = tmp_path / "CMakeLists.txt"
    check_instance.log_level = True
    assert check_instance.check() is False



@pytest.mark.skip(reason="not implemented")
def test__cmake_passive_targets__fix_inplace(repo_info, beman_standard_check_config):
    """
    Test that the fix method corrects an invalid CMakeLists.txt file.
    Note: Skipping this test as it is not implemented.
    """
    pass
