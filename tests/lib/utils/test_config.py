#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

import pytest
import yaml
from beman_tidy.lib.utils.config import validate_config, load_repo_config, get_default_config_path

def test_validate_config_valid():
    """Test that a valid configuration passes validation."""
    config = {
        "ignored_paths": ["build/", ".git/"]
    }
    assert validate_config(config) is True

def test_validate_config_empty():
    """Test that an empty configuration passes validation."""
    config = {}
    assert validate_config(config) is True

def test_validate_config_ignored_paths_not_list(capsys):
    """Test that validation fails if ignored_paths is not a list."""
    config = {
        "ignored_paths": "not a list"
    }
    assert validate_config(config) is False
    captured = capsys.readouterr()
    assert "Error: 'ignored_paths' in .beman-tidy.yaml must be a list" in captured.out

def test_validate_config_ignored_paths_invalid_entry(capsys):
    """Test that validation fails if ignored_paths contains non-string entries."""
    config = {
        "ignored_paths": [123]
    }
    assert validate_config(config) is False
    captured = capsys.readouterr()
    assert "Error: Invalid entry in 'ignored_paths'" in captured.out

def test_validate_config_ignored_paths_mapped_to_rules():
    """Test that paths in ignored_paths can be mapped to lists of rules."""
    config = {
        "ignored_paths": ["build/", {"third_party/": ["file.copyright", "cmake.*"], "vendor/": ["file.names"]}]
    }
    assert validate_config(config) is True

@pytest.mark.parametrize("rules", [None, "file.copyright", [123]])
def test_validate_config_ignored_paths_invalid_rules(rules, capsys):
    """Test that validation fails if a path is not mapped to a list of rule names."""
    config = {
        "ignored_paths": [{"third_party/": rules}]
    }
    assert validate_config(config) is False
    captured = capsys.readouterr()
    assert "Error: Invalid entry in 'ignored_paths'" in captured.out

@pytest.mark.parametrize("config", [
    {"ignored_paths": [{"README.md": ["readme.title"]}]},
    {"disabled_rules": [{"readme.title": ["README.md"]}]},
])
def test_validate_config_mandatory_file_mapped(config, capsys):
    """Test that validation fails if a mandatory file is ignored for some rules."""
    assert validate_config(config) is False
    captured = capsys.readouterr()
    assert "Error: Cannot ignore mandatory file 'README.md'" in captured.out

def test_validate_config_mandatory_file_ignored(capsys):
    """Test that validation fails if a mandatory file is ignored."""
    config = {
        "ignored_paths": ["README.md"]
    }
    assert validate_config(config) is False
    captured = capsys.readouterr()
    assert "Error: Cannot ignore mandatory file 'README.md'" in captured.out

    config = {
        "ignored_paths": ["LICENSE"]
    }
    assert validate_config(config) is False
    captured = capsys.readouterr()
    assert "Error: Cannot ignore mandatory file 'LICENSE'" in captured.out

def test_validate_config_root_ignored(capsys):
    """Test that validation fails if the root directory is ignored."""
    config = {
        "ignored_paths": ["."]
    }
    assert validate_config(config) is False
    captured = capsys.readouterr()
    assert "Error: Cannot ignore root directory" in captured.out

    config = {
        "ignored_paths": ["./"]
    }
    assert validate_config(config) is False
    captured = capsys.readouterr()
    assert "Error: Cannot ignore root directory" in captured.out

def test_validate_config_use_gitignore(capsys):
    """Test that 'use_gitignore' must be a boolean."""
    assert validate_config({"use_gitignore": True}) is True
    assert validate_config({"use_gitignore": False}) is True
    # Omitting it is valid: .gitignore is honored by default.
    assert validate_config({}) is True

    assert validate_config({"use_gitignore": "yes"}) is False
    captured = capsys.readouterr()
    assert "Error: 'use_gitignore' in .beman-tidy.yaml must be a boolean" in captured.out

def test_load_repo_config_default(tmp_path):
    """Test loading the default configuration file and merging with user config."""
    default_config_path = get_default_config_path()
    with default_config_path.open('r') as f:
        expected_config = yaml.safe_load(f) or {}

    user_config_content = {
        "ignored_paths": ["build/"]
    }
    expected_config["ignored_paths"] += user_config_content["ignored_paths"]

    config_file = tmp_path / ".beman-tidy.yaml"
    with open(config_file, "w") as f:
        yaml.dump(user_config_content, f)

    config = load_repo_config(tmp_path)
    assert config == expected_config

def test_load_repo_config_custom_path(tmp_path):
    """Test loading a configuration file from a custom path."""
    default_config_path = get_default_config_path()
    with default_config_path.open('r') as f:
        expected_config = yaml.safe_load(f) or {}

    user_config_content = {
        "ignored_paths": ["dist/"]
    }
    expected_config["ignored_paths"] += user_config_content["ignored_paths"]
    
    config_file = tmp_path / "custom_config.yaml"
    with open(config_file, "w") as f:
        yaml.dump(user_config_content, f)

    config = load_repo_config(tmp_path, config_path=str(config_file))
    assert config == expected_config

@pytest.mark.parametrize("user_config, warnings", [
    ({"ignored_paths": ["a.hpp:1", {"b.hpp:3-5": ["file.names"]}]}, 1),
    ({"disabled_rules": [{"file.names": ["a.hpp:1"]}]}, 1),
    ({"ignored_paths": ["a.hpp"]}, 0),
])
def test_load_repo_config_lines_warning(user_config, warnings, tmp_path, capsys):
    """Test that ignoring lines by number produces one warning, and ignoring whole files none."""
    (tmp_path / ".beman-tidy.yaml").write_text(yaml.dump(user_config))
    load_repo_config(tmp_path)
    assert capsys.readouterr().out.count("Warning: .beman-tidy.yaml ignores lines by number") == warnings

def test_load_repo_config_not_found_default(tmp_path):
    """Test loading when the default configuration file does not exist."""
    config = load_repo_config(tmp_path)
    assert config == yaml.safe_load(get_default_config_path().read_text())

def test_load_repo_config_not_found_custom(tmp_path, capsys):
    """Test loading when a custom configuration file does not exist."""
    with pytest.raises(SystemExit):
        load_repo_config(tmp_path, config_path=str(tmp_path / "nonexistent.yaml"))
    
    captured = capsys.readouterr()
    assert "Error: Configuration file specified not found" in captured.out

def test_load_repo_config_invalid_yaml(tmp_path, capsys):
    """Test loading an invalid YAML file."""
    config_file = tmp_path / ".beman-tidy.yaml"
    with open(config_file, "w") as f:
        f.write("invalid: yaml: :")

    with pytest.raises(SystemExit):
        load_repo_config(tmp_path)
    
    captured = capsys.readouterr()
    assert "Error loading user configuration" in captured.out

def test_load_repo_config_invalid_validation(tmp_path, capsys):
    """Test loading a configuration that fails validation."""
    config_content = {
        "ignored_paths": ["README.md"]
    }
    config_file = tmp_path / ".beman-tidy.yaml"
    with open(config_file, "w") as f:
        yaml.dump(config_content, f)

    with pytest.raises(SystemExit):
        load_repo_config(tmp_path)
    
    captured = capsys.readouterr()
    assert "Error: Cannot ignore mandatory file 'README.md'" in captured.out
