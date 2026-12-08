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
    CMakeConfigCheck,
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


def test__cmake_config__valid(repo_info, beman_standard_check_config):
    """
    Test that a valid CMakeLists.txt file passes the cmake.config check.
    """
    valid_cmake_paths = [
        # CMakeLists.txt from beman.exemplar
        Path(f"{valid_prefix}/CMakeLists-v1.txt"),
        # beman_install_library(${PROJECT_NAME} ...)
        Path(f"{valid_prefix}/valid-config-v1.txt"),
        # beman_install_library() with a variable set from ${PROJECT_NAME}
        Path(f"{valid_prefix}/valid-config-v2.txt"),
        # Hand-written config package: install(EXPORT ... NAMESPACE beman::) + config file
        Path(f"{valid_prefix}/valid-config-v3.txt"),
        # Hand-written config package: set_property() EXPORT_NAME, generated config file
        Path(f"{valid_prefix}/valid-config-v4.txt"),
        # Upper-case command, TARGETS from a list variable, explicit NAMESPACE beman::
        Path(f"{valid_prefix}/valid-config-v5.txt"),
        # Variable resolved at the beman_install_library() call, changed afterwards
        Path(f"{valid_prefix}/valid-config-v6.txt"),
        # beman_install_library() inside a called function and nested if() blocks
        Path(f"{valid_prefix}/valid-config-v7.txt"),
        # Quoted arguments
        Path(f"{valid_prefix}/valid-config-v8.txt"),
        # beman_install_library() inside a function, package name from a parameter
        Path(f"{valid_prefix}/valid-config-v9.txt"),
        # beman_install_library() inside a macro, targets from ARGN
        Path(f"{valid_prefix}/valid-config-v10.txt"),
        # Hand-written config package: final EXPORT_NAME, config file installed with RENAME
        Path(f"{valid_prefix}/valid-config-v11.txt"),
    ]

    run_check_for_each_path(
        True,
        valid_cmake_paths,
        CMakeConfigCheck,
        repo_info,
        beman_standard_check_config,
    )


def test__cmake_config__invalid(repo_info, beman_standard_check_config):
    """
    Test that an invalid CMakeLists.txt file fails the cmake.config check.
    """
    invalid_cmake_paths = [
        # CMakeLists.txt missing beman_install_library call
        Path(f"{invalid_prefix}/invalid-config-v1.txt"),
        # CMakeLists.txt with beman_install_library referencing wrong library name
        Path(f"{invalid_prefix}/invalid-config-v2.txt"),
        # beman_install_library() for a name that only starts with the library name
        Path(f"{invalid_prefix}/invalid-config-v3.txt"),
        # install(EXPORT ... NAMESPACE beman::) without installing the config file
        Path(f"{invalid_prefix}/invalid-config-v4.txt"),
        # beman_install_library() without the library target in TARGETS
        Path(f"{invalid_prefix}/invalid-config-v5.txt"),
        # beman_install_library() with a NAMESPACE other than beman::
        Path(f"{invalid_prefix}/invalid-config-v6.txt"),
        # Hand-written config package without EXPORT_NAME <short_name>
        Path(f"{invalid_prefix}/invalid-config-v7.txt"),
        # Hand-written config package: beman:: namespace on a different export set
        Path(f"{invalid_prefix}/invalid-config-v8.txt"),
        # beman_install_library() with an unresolvable package name
        Path(f"{invalid_prefix}/invalid-config-v9.txt"),
        # beman_install_library() only inside a function that is never called
        Path(f"{invalid_prefix}/invalid-config-v10.txt"),
        # beman_install_library() only inside if(FALSE) / elseif(0)
        Path(f"{invalid_prefix}/invalid-config-v11.txt"),
        # Variable holds another name at the beman_install_library() call
        Path(f"{invalid_prefix}/invalid-config-v12.txt"),
        # beman_install_library() only inside while(FALSE)
        Path(f"{invalid_prefix}/invalid-config-v13.txt"),
        # Hand-written config package: a later EXPORT_NAME overrides <short_name>
        Path(f"{invalid_prefix}/invalid-config-v14.txt"),
        # Hand-written config package: config file installed with RENAME to another name
        Path(f"{invalid_prefix}/invalid-config-v15.txt"),
        # Function parameter shadows a caller variable of the same name
        Path(f"{invalid_prefix}/invalid-config-v16.txt"),
    ]

    run_check_for_each_path(
        False,
        invalid_cmake_paths,
        CMakeConfigCheck,
        repo_info,
        beman_standard_check_config,
    )


@pytest.mark.skip(reason="not implemented")
def test__cmake_config__fix_inplace(repo_info, beman_standard_check_config):
    """
    Test that the fix method corrects an invalid CMakeLists.txt file.
    Note: Skipping this test as it is not implemented.
    """
    pass
