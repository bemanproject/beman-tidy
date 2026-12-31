#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

from pathlib import Path
from beman_tidy.lib.checks.beman_standard.directory import DirectoryDocsCheck
from beman_tidy.lib.utils.config import get_rule_repo_info, is_ignored

# These tests cover the 'ignored_paths' patterns alone, so .gitignore is off:
# see test_config_gitignore.py for how the two sources combine.

def test_is_ignored_exact_file():
    """Test that an exact file path is correctly identified as ignored."""
    repo_info = {
        "config": {
            "ignored_paths": ["include/beman/optional/config.hpp"],
            "use_gitignore": False,
        }
    }
    # Path is ignored
    assert is_ignored(repo_info, Path("include/beman/optional/config.hpp")) is True
    # Similar path is NOT ignored
    assert is_ignored(repo_info, Path("include/beman/optional/other.hpp")) is False

def test_is_ignored_directory():
    """Test that ignoring a directory also ignores all its contents."""
    repo_info = {
        "config": {
            "ignored_paths": ["build/"],
            "use_gitignore": False,
        }
    }
    # Exact directory match
    assert is_ignored(repo_info, Path("build")) is True
    # Child file match
    assert is_ignored(repo_info, Path("build/main.o")) is True
    # Nested child match
    assert is_ignored(repo_info, Path("build/debug/output.log")) is True
    # Unrelated path is NOT ignored
    assert is_ignored(repo_info, Path("src/main.cpp")) is False

def test_is_ignored_multiple_paths():
    """Test that multiple ignored paths are all respected."""
    repo_info = {
        "config": {
            "ignored_paths": ["build/", "temp.txt", "docs/internal/"],
            "use_gitignore": False,
        }
    }
    assert is_ignored(repo_info, Path("build/file.txt")) is True
    assert is_ignored(repo_info, Path("temp.txt")) is True
    assert is_ignored(repo_info, Path("docs/internal/secret.md")) is True
    assert is_ignored(repo_info, Path("docs/readme.md")) is False

def test_checks_see_only_files_not_ignored(tmp_path, repo_info, beman_standard_check_config):
    """Test that an ignored file is missing for a check, and so is a directory with only ignored files."""
    for path in ["docs/kept.md", "docs/ignored.md", "lib/ignored.md"]:
        (tmp_path / path).parent.mkdir(exist_ok=True)
        (tmp_path / path).touch()
    repo_info.update(top_level=tmp_path, config={"ignored_paths": ["ignored.md"], "use_gitignore": False})
    check = DirectoryDocsCheck(repo_info, beman_standard_check_config)

    assert list(check.find_files(tmp_path)) == [tmp_path / "docs/kept.md"]
    assert check.exists(tmp_path / "docs")
    assert not check.exists(tmp_path / "lib")

def test_is_ignored_no_config():
    """Test behavior when no ignored_paths are configured."""
    repo_info = {"config": {"use_gitignore": False}}
    assert is_ignored(repo_info, Path("src/main.cpp")) is False

def test_is_ignored_slash_handling():
    """Test that trailing slashes in config don't affect matching consistency."""
    repo_info = {
        "config": {
            "ignored_paths": ["build", "docs/"],
            "use_gitignore": False,
        }
    }
    # Both should work whether or not they have a trailing slash in config
    assert is_ignored(repo_info, Path("build/test.o")) is True
    assert is_ignored(repo_info, Path("docs/test.md")) is True

def test_is_ignored_mapped_to_rules():
    """Test that paths mapped to rules, from both 'ignored_paths' and 'disabled_rules', are ignored only for those rules."""
    repo_info = {
        "config": {
            "ignored_paths": ["build/", {"third_party/": ["file.copyright", "cmake.*"]}],
            "disabled_rules": [{"file.*": ["examples/"]}],
            "use_gitignore": False,
        }
    }
    copyright_repo_info = get_rule_repo_info(repo_info, "file.copyright")
    assert is_ignored(copyright_repo_info, Path("build/main.o")) is True
    assert is_ignored(copyright_repo_info, Path("third_party/dep.hpp")) is True
    assert is_ignored(copyright_repo_info, Path("examples/main.cpp")) is True

    cmake_repo_info = get_rule_repo_info(repo_info, "cmake.default")
    assert is_ignored(cmake_repo_info, Path("third_party/dep.hpp")) is True
    assert is_ignored(cmake_repo_info, Path("examples/main.cpp")) is False

    readme_repo_info = get_rule_repo_info(repo_info, "readme.title")
    assert is_ignored(readme_repo_info, Path("build/main.o")) is True
    assert is_ignored(readme_repo_info, Path("third_party/dep.hpp")) is False
    assert is_ignored(repo_info, Path("third_party/dep.hpp")) is False

def test_get_rule_repo_info_twice():
    """Test that resolving the repository info again for the same rule changes nothing."""
    repo_info = {
        "config": {
            "ignored_paths": ["build/", {"third_party/": ["file.*"]}],
            "disabled_rules": ["readme.title", {"file.copyright": ["examples/"]}],
        }
    }
    copyright_repo_info = get_rule_repo_info(repo_info, "file.copyright")
    assert copyright_repo_info["config"]["ignored_paths"] == ["build/", "third_party/", "examples/"]
    assert get_rule_repo_info(copyright_repo_info, "file.copyright") == copyright_repo_info
