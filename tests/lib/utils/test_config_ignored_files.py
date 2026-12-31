#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

from pathlib import Path
from beman_tidy.lib.checks.beman_standard.directory import DirectoryDocsCheck
from beman_tidy.lib.utils.config import get_rule_repo_info, is_ignored, validate_config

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

def get_ignored_lines(repo_info, path):
    """Get which of the first 9 lines of a file are ignored."""
    return [line for line in range(1, 10) if is_ignored(repo_info, Path(path), line=line)]

def test_is_ignored_lines():
    """Test that an entry with lines ignores only those lines, and one without lines ignores all of them."""
    repo_info = {"config": {"ignored_paths": ["include/a.hpp:3-5", "include/a.hpp:8", "include/b.hpp"], "use_gitignore": False}}
    assert get_ignored_lines(repo_info, "include/a.hpp") == [3, 4, 5, 8]
    assert is_ignored(repo_info, Path("include/a.hpp")) is False
    assert get_ignored_lines(repo_info, "include/b.hpp") == [1, 2, 3, 4, 5, 6, 7, 8, 9]
    assert is_ignored(repo_info, Path("include/b.hpp")) is True

def test_is_ignored_reincluded_lines():
    """Test that '!' with lines checks only those lines of an ignored file."""
    repo_info = {"config": {"ignored_paths": ["include/a.hpp", "!include/a.hpp:3-5"], "use_gitignore": False}}
    assert get_ignored_lines(repo_info, "include/a.hpp") == [1, 2, 6, 7, 8, 9]
    assert is_ignored(repo_info, Path("include/a.hpp")) is False

def test_is_ignored_lines_per_rule():
    """Test that lines mapped to rules, from both 'ignored_paths' and 'disabled_rules', are ignored only for those rules."""
    repo_info = {
        "config": {
            "ignored_paths": [{"include/a.hpp:3-5": ["cpp.*"]}],
            "disabled_rules": [{"file.copyright": ["include/a.hpp:1-2"]}],
            "use_gitignore": False,
        }
    }
    assert get_ignored_lines(get_rule_repo_info(repo_info, "cpp.no_flag_forking"), "include/a.hpp") == [3, 4, 5]
    assert get_ignored_lines(get_rule_repo_info(repo_info, "file.copyright"), "include/a.hpp") == [1, 2]
    assert get_ignored_lines(get_rule_repo_info(repo_info, "cmake.default"), "include/a.hpp") == []

def test_validate_config_lines():
    """Test that only ranges that start from line 1 and do not go backwards are accepted."""
    assert validate_config({"ignored_paths": ["a.hpp:1", "a.hpp:3-5", "!a.hpp:4"]}) is True
    for path in ("a.hpp:0-5", "a.hpp:5-3", "README.md:3"):
        assert validate_config({"ignored_paths": [path]}) is False
