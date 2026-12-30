#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

import pytest
from pathlib import Path

from tests.utils.path_runners import (
    run_check_for_each_path,
    run_fix_inplace_for_each_file_path,
)

# Actual tested checks.
from beman_tidy.lib.checks.beman_standard.cmake import (
    CMakeDefaultCheck,
    CMakeUseFindPackageCheck,
    CMakeProjectNameCheck,
    CMakeLibraryNameCheck,
    CMakeLibraryAliasCheck,
    CMakeTargetNamesCheck,
    CMakeSkipTestsCheck,
    CMakeSkipExamplesCheck,
    CMakeAvoidPassthroughsCheck,
    CMakeNoSingleUseVarsCheck,
    CMakeImplicitDefaultsCheck,
    CMakeConfigCheck,
    CMakePassiveProjectsCheck,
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
        # if()/else() that adds the library in both branches (modules toggle)
        Path(f"{valid_prefix}/valid-default-v2.txt"),
        # if()/elseif()/else() that adds the library in every branch
        Path(f"{valid_prefix}/valid-default-v3.txt"),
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
        # if()/elseif() without else(): no branch adds the library when both are false
        Path(f"{invalid_prefix}/invalid-default-v3.txt"),
        # if()/else() where the else() branch adds only an alias
        Path(f"{invalid_prefix}/invalid-default-v4.txt"),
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


def test__cmake_use_find_package__valid(repo_info, beman_standard_check_config):
    """
    Test that repositories that do not fetch dependencies with FetchContent or
    ExternalProject (outside the root infra/, cmake/ and papers/ directories) pass
    the check.
    """
    valid_repo_paths = [
        # Repo with find_package dependencies
        Path(f"{valid_prefix}/repo-exemplar-v1/"),
        # Repo with FetchContent only under infra/ (excluded from the check)
        Path(f"{valid_prefix}/repo-exemplar-v2/"),
        # Repo with a git submodule: covered by repository.disallow_git_submodules
        Path(f"{valid_prefix}/repo-exemplar-v3/"),
        # tests/ CMakeLists.txt only mentions FetchContent_Declare in a comment
        Path(f"{valid_prefix}/repo-exemplar-v4/"),
        # tests/ CMakeLists.txt cannot be parsed; it is skipped, not reported
        Path(f"{valid_prefix}/repo-exemplar-v5/"),
        # FetchContent only in tests/vendored/, which .gitignore ignores
        Path(f"{valid_prefix}/repo-exemplar-v6/"),
        # Root *.cmake uses ExternalProject_Add without a download step
        Path(f"{valid_prefix}/repo-exemplar-v7/"),
        # FetchContent only in the root cmake/ directory (opt-in tooling)
        Path(f"{valid_prefix}/repo-exemplar-v8/"),
        # FetchContent of the mpark/wg21 paper framework in the root papers/
        Path(f"{valid_prefix}/repo-exemplar-v9/"),
        # ExternalProject_Add / FetchContent_Populate calls that do not download
        Path(f"{valid_prefix}/repo-exemplar-v10/"),
    ]

    run_check_for_each_path(
        True,
        valid_repo_paths,
        CMakeUseFindPackageCheck,
        repo_info,
        beman_standard_check_config,
    )


def test__cmake_use_find_package__invalid(repo_info, beman_standard_check_config):
    """
    Test that repositories that fetch dependencies with FetchContent or
    ExternalProject fail the check.
    """
    invalid_repo_paths = [
        # Root CMakeLists.txt uses FetchContent_Declare
        Path(f"{invalid_prefix}/repo-exemplar-v1/"),
        # tests/ CMakeLists.txt uses FetchContent_Declare
        Path(f"{invalid_prefix}/repo-exemplar-v2/"),
        # examples/ CMakeLists.txt uses FetchContent_Declare
        Path(f"{invalid_prefix}/repo-exemplar-v3/"),
        # Root deps.cmake uses lowercase fetchcontent_declare
        Path(f"{invalid_prefix}/repo-exemplar-v4/"),
        # tests/infra/ is project code, not the root infra/ directory
        Path(f"{invalid_prefix}/repo-exemplar-v5/"),
        # Root CMakeLists.txt downloads a dependency with ExternalProject_Add
        Path(f"{invalid_prefix}/repo-exemplar-v6/"),
        # examples/ uses lowercase externalproject_add with a URL
        Path(f"{invalid_prefix}/repo-exemplar-v7/"),
        # src/beman/exemplar/CMakeLists.txt uses FetchContent_Declare
        Path(f"{invalid_prefix}/repo-exemplar-v8/"),
        # Root CMakeLists.txt downloads with FetchContent_Populate directly
        Path(f"{invalid_prefix}/repo-exemplar-v9/"),
    ]

    run_check_for_each_path(
        False,
        invalid_repo_paths,
        CMakeUseFindPackageCheck,
        repo_info,
        beman_standard_check_config,
    )


@pytest.mark.skip(reason="not implemented")
def test__cmake_use_find_package__fix_inplace(repo_info, beman_standard_check_config):
    """
    Test that the fix method corrects invalid dependency fetching.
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


def test__cmake_avoid_passthroughs__valid(repo_info, beman_standard_check_config):
    """
    Test that a valid CMakeLists.txt file passes the cmake.avoid_passthroughs check.
    """
    valid_cmake_paths = [
        # CMakeLists.txt from beman.exemplar
        Path(f"{valid_prefix}/CMakeLists-v1.txt"),
        # Commented-out shallow add_subdirectory(src) is ignored
        Path(f"{valid_prefix}/valid-avoid_passthroughs-v1.txt"),
        # include() may define targets, so the root is not passthrough-only
        Path(f"{valid_prefix}/valid-avoid_passthroughs-v2.txt"),
        # Unparsable tests/CMakeLists.txt and non-UTF-8 examples/CMakeLists.txt do not crash
        Path(f"{valid_prefix}/valid-avoid_passthroughs-repo-v2/"),
    ]

    run_check_for_each_path(
        True,
        valid_cmake_paths,
        CMakeAvoidPassthroughsCheck,
        repo_info,
        beman_standard_check_config,
    )

    # Repository whose only passthrough CMakeLists.txt (third_party/dep/) is under ignored_paths
    run_check_for_each_path(
        True,
        [Path(f"{valid_prefix}/valid-avoid_passthroughs-repo-v1/")],
        CMakeAvoidPassthroughsCheck,
        dict(repo_info, config={"ignored_paths": ["third_party/"]}),
        beman_standard_check_config,
    )

    run_check_for_each_path(
        True,
        [Path(f"{valid_prefix}/valid-avoid_passthroughs-repo-v1/")],
        CMakeAvoidPassthroughsCheck,
        dict(repo_info, config={"ignored_paths": [{"third_party/": ["cmake.avoid_passthroughs"]}]}),
        beman_standard_check_config,
    )

    run_check_for_each_path(
        True,
        [Path(f"{valid_prefix}/valid-avoid_passthroughs-repo-v1/")],
        CMakeAvoidPassthroughsCheck,
        dict(repo_info, config={"disabled_rules": [{"cmake.*": ["third_party/"]}]}),
        beman_standard_check_config,
    )


def test__cmake_avoid_passthroughs__invalid(repo_info, beman_standard_check_config):
    """
    Test that an invalid CMakeLists.txt file fails the cmake.avoid_passthroughs check.
    """
    invalid_cmake_paths = [
        # Root CMakeLists.txt with add_subdirectory(src)
        Path(f"{invalid_prefix}/invalid-avoid_passthroughs-v1.txt"),
        # Root CMakeLists.txt with add_subdirectory(beman)
        Path(f"{invalid_prefix}/invalid-avoid_passthroughs-v2.txt"),
        # Passthrough-only CMakeLists.txt with shallow add_subdirectory
        Path(f"{invalid_prefix}/invalid-avoid_passthroughs-v3.txt"),
        # Root CMakeLists.txt with quoted add_subdirectory("src")
        Path(f"{invalid_prefix}/invalid-avoid_passthroughs-v4.txt"),
        # Upper-case commands: CMake command names are case-insensitive
        Path(f"{invalid_prefix}/invalid-avoid_passthroughs-v5.txt"),
        # Root CMakeLists.txt with add_subdirectory(./src/)
        Path(f"{invalid_prefix}/invalid-avoid_passthroughs-v6.txt"),
        # Repository with src/beman/CMakeLists.txt containing only add_subdirectory(exemplar)
        Path(f"{invalid_prefix}/invalid-avoid_passthroughs-repo-v1/"),
        # Repository with tests/CMakeLists.txt containing only ADD_SUBDIRECTORY(beman/exemplar)
        Path(f"{invalid_prefix}/invalid-avoid_passthroughs-repo-v2/"),
        # Repository with a non-UTF-8 examples/CMakeLists.txt containing only add_subdirectory()
        Path(f"{invalid_prefix}/invalid-avoid_passthroughs-repo-v3/"),
    ]

    run_check_for_each_path(
        False,
        invalid_cmake_paths,
        CMakeAvoidPassthroughsCheck,
        repo_info,
        beman_standard_check_config,
    )

    run_check_for_each_path(
        False,
        [Path(f"{valid_prefix}/valid-avoid_passthroughs-repo-v1/")],
        CMakeAvoidPassthroughsCheck,
        dict(repo_info, config={"ignored_paths": [{"third_party/": ["cmake.default"]}], "disabled_rules": [{"file.*": ["third_party/"]}]}),
        beman_standard_check_config,
    )


@pytest.mark.skip(reason="not implemented")
def test__cmake_avoid_passthroughs__fix_inplace(repo_info, beman_standard_check_config):
    """
    Test that the fix method corrects an invalid CMakeLists.txt file.
    Note: Skipping this test as it is not implemented.
    """
    pass


def test__cmake_no_single_use_vars__valid(repo_info, beman_standard_check_config):
    """
    Test that a valid CMakeLists.txt file passes the cmake.no_single_use_vars check.
    """
    valid_cmake_paths = [
        # CMakeLists.txt from beman.exemplar
        Path(f"{valid_prefix}/CMakeLists-v1.txt"),
        # Variable also used as a bare name in if()
        Path(f"{valid_prefix}/valid-no_single_use_vars-v1.txt"),
        # CMake built-in variables (CMAKE_*, BUILD_SHARED_LIBS)
        Path(f"{valid_prefix}/valid-no_single_use_vars-v2.txt"),
        # Variable assigned on several branches
        Path(f"{valid_prefix}/valid-no_single_use_vars-v3.txt"),
        # Variables used by list(APPEND) and foreach(IN LISTS)
        Path(f"{valid_prefix}/valid-no_single_use_vars-v4.txt"),
        # CACHE and ENV{} variables
        Path(f"{valid_prefix}/valid-no_single_use_vars-v5.txt"),
        # Variables read by name in while(), elseif(), foreach(ZIP_LISTS), string(APPEND)
        Path(f"{valid_prefix}/valid-no_single_use_vars-v6.txt"),
        # cmake_path() <path-var>, if(DEFINED), file-scope variable read in a function
        Path(f"{valid_prefix}/valid-no_single_use_vars-v7.txt"),
        # Repository: second use in an add_subdirectory() scope and in an include()d module
        Path(f"{valid_prefix}/repo-no_single_use_vars-v1"),
    ]

    run_check_for_each_path(
        True,
        valid_cmake_paths,
        CMakeNoSingleUseVarsCheck,
        repo_info,
        beman_standard_check_config,
    )


def test__cmake_no_single_use_vars__invalid(repo_info, beman_standard_check_config):
    """
    Test that an invalid CMakeLists.txt file fails the cmake.no_single_use_vars check.
    """
    invalid_cmake_paths = [
        # Single-use list variable
        Path(f"{invalid_prefix}/invalid-no_single_use_vars-v1.txt"),
        # Single-use scalar variable
        Path(f"{invalid_prefix}/invalid-no_single_use_vars-v2.txt"),
        # Upper-case SET()
        Path(f"{invalid_prefix}/invalid-no_single_use_vars-v3.txt"),
        # Second reference only inside a comment
        Path(f"{invalid_prefix}/invalid-no_single_use_vars-v4.txt"),
        # Lower-case "cache" is a value, not the CACHE keyword
        Path(f"{invalid_prefix}/invalid-no_single_use_vars-v5.txt"),
        # Bare name in message() is a literal, not a use
        Path(f"{invalid_prefix}/invalid-no_single_use_vars-v6.txt"),
        # Operand of if(TARGET) and a quoted if() operand are not variable reads
        Path(f"{invalid_prefix}/invalid-no_single_use_vars-v7.txt"),
        # Bracket argument is not expanded
        Path(f"{invalid_prefix}/invalid-no_single_use_vars-v8.txt"),
        # Same local name in two functions, each used once
        Path(f"{invalid_prefix}/invalid-no_single_use_vars-v9.txt"),
        # Repository: the only use is in an add_subdirectory() scope
        Path(f"{invalid_prefix}/repo-no_single_use_vars-v1"),
    ]

    run_check_for_each_path(
        False,
        invalid_cmake_paths,
        CMakeNoSingleUseVarsCheck,
        repo_info,
        beman_standard_check_config,
    )

    # Repository: the second use is in an ignored path, so it does not count
    repo_info["config"] = {"ignored_paths": ["extras/"]}
    run_check_for_each_path(
        False,
        [Path(f"{invalid_prefix}/repo-no_single_use_vars-v2")],
        CMakeNoSingleUseVarsCheck,
        repo_info,
        beman_standard_check_config,
    )


@pytest.mark.skip(reason="not implemented")
def test__cmake_no_single_use_vars__fix_inplace(repo_info, beman_standard_check_config):
    """
    Test that the fix method corrects an invalid CMakeLists.txt file.
    Note: Skipping this test as it is not implemented.
    """
    pass


def test__cmake_implicit_defaults__valid(repo_info, beman_standard_check_config):
    """
    Test that a valid CMakeLists.txt file passes the cmake.implicit_defaults check.
    """
    valid_cmake_paths = [
        Path(f"{valid_prefix}/CMakeLists-v1.txt"),
        Path(f"{valid_prefix}/valid-implicit_defaults-v1.txt"),
        # C++ modules install and non-default destinations
        Path(f"{valid_prefix}/valid-implicit_defaults-v2.txt"),
        # Comments in install(), mixed and non-default top-level destinations
        Path(f"{valid_prefix}/valid-implicit_defaults-v3.txt"),
        # Literal paths, generic fallbacks, shared and unknown targets
        Path(f"{valid_prefix}/valid-implicit_defaults-v4.txt"),
        # Module libraries, bundles, single DLL artifacts, header properties
        Path(f"{valid_prefix}/valid-implicit_defaults-v5.txt"),
    ]

    run_check_for_each_path(
        True,
        valid_cmake_paths,
        CMakeImplicitDefaultsCheck,
        repo_info,
        beman_standard_check_config,
    )


def test__cmake_implicit_defaults__invalid(repo_info, beman_standard_check_config):
    """
    Test that an invalid CMakeLists.txt file fails the cmake.implicit_defaults check.
    """
    invalid_cmake_paths = [
        Path(f"{invalid_prefix}/invalid-implicit_defaults-v1.txt"),
        Path(f"{invalid_prefix}/invalid-implicit_defaults-v2.txt"),
        # Default destinations with a trailing slash or quotes, inside if()
        Path(f"{invalid_prefix}/invalid-implicit_defaults-v3.txt"),
        # Executable installed to the default binary directory
        Path(f"{invalid_prefix}/invalid-implicit_defaults-v4.txt"),
        # Header file set with a custom name
        Path(f"{invalid_prefix}/invalid-implicit_defaults-v5.txt"),
        # File set extended without TYPE, shared library with all defaults
        Path(f"{invalid_prefix}/invalid-implicit_defaults-v6.txt"),
    ]

    run_check_for_each_path(
        False,
        invalid_cmake_paths,
        CMakeImplicitDefaultsCheck,
        repo_info,
        beman_standard_check_config,
    )


def test__cmake_implicit_defaults__fix_inplace(
    tmp_path, repo_info, beman_standard_check_config
):
    """
    Test that the fix method removes only the default destinations from invalid CMakeLists.txt files.
    """
    invalid_cmake_paths = [
        Path(f"{invalid_prefix}/invalid-implicit_defaults-v1.txt"),
        Path(f"{invalid_prefix}/invalid-implicit_defaults-v2.txt"),
        Path(f"{invalid_prefix}/invalid-implicit_defaults-v3.txt"),
        Path(f"{invalid_prefix}/invalid-implicit_defaults-v4.txt"),
        Path(f"{invalid_prefix}/invalid-implicit_defaults-v5.txt"),
        Path(f"{invalid_prefix}/invalid-implicit_defaults-v6.txt"),
    ]

    run_fix_inplace_for_each_file_path(
        invalid_cmake_paths,
        CMakeImplicitDefaultsCheck,
        repo_info,
        beman_standard_check_config,
    )

    # The rest of install() is kept: fixing v1 yields the valid v1 file.
    cmake_path = tmp_path / "CMakeLists.txt"
    cmake_path.write_text(invalid_cmake_paths[0].read_text())
    check_instance = CMakeImplicitDefaultsCheck(repo_info, beman_standard_check_config)
    check_instance.path = cmake_path
    assert check_instance.fix() is True
    assert (
        cmake_path.read_text()
        == Path(f"{valid_prefix}/valid-implicit_defaults-v1.txt").read_text()
    )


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


def test__cmake_passive_projects__valid(repo_info, beman_standard_check_config):
    """
    Test that CMake files which don't override user compilation flags pass the
    cmake.passive_projects check.
    """
    valid_cmake_paths = [
        # No compilation flags set at all.
        Path(f"{valid_prefix}/passive_projects-v1"),
        # Forbidden set() calls only in comments.
        Path(f"{valid_prefix}/passive_projects-v2"),
        # Flags set in a file included only from a toolchain file.
        Path(f"{valid_prefix}/passive_projects-v4"),
        # CMAKE_CXX_STANDARD set only as a default, inside if(NOT DEFINED ...).
        Path(f"{valid_prefix}/passive_projects-v5"),
        # Toolchain file named in CMakePresets.json, and a file it includes
        # relative to the top-level source directory.
        Path(f"{valid_prefix}/passive_projects-v6"),
        # Defaults only: if(NOT <variable>) and a CACHE entry without FORCE.
        Path(f"{valid_prefix}/passive_projects-v7"),
        # A CMake file that cannot be parsed is checked line by line; this one
        # has nothing to report.
        Path(f"{valid_prefix}/passive_projects-v8"),
        # CMAKE_CXX_FLAGS_<CONFIG> set only as a default.
        Path(f"{valid_prefix}/passive_projects-v9"),
        # Linker flags, CMAKE_POSITION_INDEPENDENT_CODE and
        # CMAKE_INTERPROCEDURAL_OPTIMIZATION set only as defaults.
        Path(f"{valid_prefix}/passive_projects-v10"),
        # string()/list() calls that only read the flags into another variable,
        # and a CACHE entry without FORCE, in a parsed and an unparseable file.
        Path(f"{valid_prefix}/passive_projects-v11"),
    ]

    run_check_for_each_path(
        True,
        valid_cmake_paths,
        CMakePassiveProjectsCheck,
        repo_info,
        beman_standard_check_config,
    )


def test__cmake_passive_projects__invalid(repo_info, beman_standard_check_config):
    """
    Test that CMake files overriding user compilation flags fail the
    cmake.passive_projects check.
    """
    invalid_cmake_paths = [
        # set(CMAKE_CXX_STANDARD 20)
        Path(f"{invalid_prefix}/invalid-passive_projects-v1"),
        # set(CMAKE_CXX_FLAGS "-Wall")
        Path(f"{invalid_prefix}/invalid-passive_projects-v2"),
        # set(CMAKE_CXX_STANDARD_REQUIRED ON)
        Path(f"{invalid_prefix}/invalid-passive_projects-v3"),
        # Uppercase SET() in examples/CMakeLists.txt, under if(PROJECT_IS_TOP_LEVEL).
        Path(f"{invalid_prefix}/invalid-passive_projects-v4"),
        # Flags set in a .cmake file included from CMakeLists.txt, not a toolchain.
        Path(f"{invalid_prefix}/invalid-passive_projects-v5"),
        # Unconditional set() in the else() branch of if(NOT DEFINED ...).
        Path(f"{invalid_prefix}/invalid-passive_projects-v6"),
        # string(APPEND CMAKE_CXX_FLAGS ...)
        Path(f"{invalid_prefix}/invalid-passive_projects-v7"),
        # set(CMAKE_CXX_FLAGS_RELEASE ...)
        Path(f"{invalid_prefix}/invalid-passive_projects-v8"),
        # set(CMAKE_CXX_EXTENSIONS OFF)
        Path(f"{invalid_prefix}/invalid-passive_projects-v9"),
        # set(CMAKE_CXX_STANDARD ... PARENT_SCOPE) inside a function().
        Path(f"{invalid_prefix}/invalid-passive_projects-v10"),
        # CACHE entry with FORCE replaces the user's value.
        Path(f"{invalid_prefix}/invalid-passive_projects-v11"),
        # list(APPEND CMAKE_CXX_FLAGS ...)
        Path(f"{invalid_prefix}/invalid-passive_projects-v12"),
        # A toolchain-named file included by CMakeLists.txt is project code.
        Path(f"{invalid_prefix}/invalid-passive_projects-v13"),
        # A helper included by both a toolchain file and project code.
        Path(f"{invalid_prefix}/invalid-passive_projects-v14"),
        # if(NOT DEFINED ...) on a differently-cased variable is not a guard.
        Path(f"{invalid_prefix}/invalid-passive_projects-v15"),
        # A file that cannot be parsed still fails if it sets flags.
        Path(f"{invalid_prefix}/invalid-passive_projects-v16"),
        # ... or if it appends to them.
        Path(f"{invalid_prefix}/invalid-passive_projects-v18"),
        # set(CMAKE_CXX_FLAGS_<CONFIG> ...) for a custom configuration.
        Path(f"{invalid_prefix}/invalid-passive_projects-v17"),
        # set(CMAKE_C_FLAGS ...)
        Path(f"{invalid_prefix}/invalid-passive_projects-v19"),
        # string(APPEND CMAKE_EXE_LINKER_FLAGS ...)
        Path(f"{invalid_prefix}/invalid-passive_projects-v20"),
        # set(CMAKE_SHARED_LINKER_FLAGS_RELEASE ...)
        Path(f"{invalid_prefix}/invalid-passive_projects-v21"),
        # list(APPEND CMAKE_MODULE_LINKER_FLAGS ...)
        Path(f"{invalid_prefix}/invalid-passive_projects-v22"),
        # set(CMAKE_STATIC_LINKER_FLAGS ...)
        Path(f"{invalid_prefix}/invalid-passive_projects-v23"),
        # set(CMAKE_POSITION_INDEPENDENT_CODE ON)
        Path(f"{invalid_prefix}/invalid-passive_projects-v24"),
        # set(CMAKE_INTERPROCEDURAL_OPTIMIZATION ON)
        Path(f"{invalid_prefix}/invalid-passive_projects-v25"),
        # set(CMAKE_INTERPROCEDURAL_OPTIMIZATION_<CONFIG> ON)
        Path(f"{invalid_prefix}/invalid-passive_projects-v26"),
        # ${CMAKE_CURRENT_SOURCE_DIR} in a file included from cmake/ is the
        # top-level source directory, so the toolchain-named file is project code.
        Path(f"{invalid_prefix}/invalid-passive_projects-v27"),
        # ... also when the helper is included from another source directory too.
        Path(f"{invalid_prefix}/invalid-passive_projects-v28"),
        # if(NOT <boolean>) also runs when the user set it OFF.
        Path(f"{invalid_prefix}/invalid-passive_projects-v29"),
        Path(f"{invalid_prefix}/invalid-passive_projects-v30"),
        # string(REPLACE ...) and string(REGEX REPLACE ...) into the flags.
        Path(f"{invalid_prefix}/invalid-passive_projects-v31"),
        Path(f"{invalid_prefix}/invalid-passive_projects-v32"),
        # ... and string(REPLACE ...) over two lines, with a quoted output
        # variable, in an unparseable file.
        Path(f"{invalid_prefix}/invalid-passive_projects-v33"),
        # CACHE ... FORCE) in an unparseable file.
        Path(f"{invalid_prefix}/invalid-passive_projects-v34"),
    ]

    run_check_for_each_path(
        False,
        invalid_cmake_paths,
        CMakePassiveProjectsCheck,
        repo_info,
        beman_standard_check_config,
    )


@pytest.mark.skip(reason="not implemented")
def test__cmake_passive_projects__fix_inplace(repo_info, beman_standard_check_config):
    """
    Test that the fix method corrects an invalid CMake file.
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
