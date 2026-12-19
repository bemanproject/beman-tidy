#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

import fnmatch
import sys
import yaml
import logging

from functools import lru_cache
from pathlib import Path

from pathspec import GitIgnoreSpec

from beman_tidy.lib.utils import ignore
from beman_tidy.lib.utils.logger_config import setup_logging

setup_logging()

# .gitignore is honored unless the repository configuration opts out.
DEFAULT_USE_GITIGNORE = True

def validate_config(config):
    """
    Validate the repository configuration.
    Ensures mandatory files are not ignored.
    Returns True if valid, False otherwise.
    """
    ignored_paths = config.get("ignored_paths")
    if ignored_paths is None:
        ignored_paths = []

    if not isinstance(ignored_paths, list):
        logging.error(f"Error: 'ignored_paths' in .beman-tidy.yaml must be a list, but got {type(ignored_paths).__name__}.")
        return False

    for path in ignored_paths:
        if not isinstance(path, str):
            logging.error(f"Error: Invalid entry in 'ignored_paths': {path}. Must be a string.")
            return False

        clean_path = path.rstrip("/")
        # Check for exact match
        if clean_path in ignore.MANDATORY_PATHS:
            logging.error(f"Error: Cannot ignore mandatory file '{clean_path}' in .beman-tidy.yaml")
            return False
        
        # Check if ignoring root directory
        if clean_path == "." or clean_path == "":
            logging.error("Error: Cannot ignore root directory in .beman-tidy.yaml")
            return False
             
    if not _validate_rule_ignored_paths(config):
        return False

    if not _validate_disabled_rules(config):
        return False

    if not _validate_use_gitignore(config):
        return False

    return True


def _validate_use_gitignore(config):
    """
    Validate the 'use_gitignore' configuration.
    Returns True if valid, False otherwise.
    """
    use_gitignore = config.get("use_gitignore")
    if use_gitignore is None:
        return True

    if not isinstance(use_gitignore, bool):
        logging.error(f"Error: 'use_gitignore' in .beman-tidy.yaml must be a boolean, but got {type(use_gitignore).__name__}.")
        return False

    return True


def _validate_rule_ignored_paths(config):
    entries = config.get("rule_ignored_paths", {})
    if not isinstance(entries, dict):
        logging.error("'rule_ignored_paths' must be a mapping of rule names to lists of paths.")
        return False

    for rule, paths in entries.items():
        if not isinstance(rule, str) or not isinstance(paths, list):
            logging.error("Invalid 'rule_ignored_paths' entry for %r. Expected a string key and a list.", rule)
            return False
        for path in paths:
            if not isinstance(path, str) or path.lstrip().startswith("!"):
                logging.error("'rule_ignored_paths' for %r accepts only string exclusions, got %r.", rule, path)
                return False
            clean_path = path.rstrip("/")
            if clean_path in ignore.MANDATORY_PATHS or clean_path in ("", "."):
                logging.error("Cannot ignore mandatory files or the root in 'rule_ignored_paths' for %r: %r", rule, path)
                return False
    return True


def _validate_disabled_rules(config):
    """
    Validate the 'disabled_rules' configuration.
    Returns True if valid, False otherwise.
    """
    disabled_rules = config.get("disabled_rules")
    if disabled_rules is None:
        disabled_rules = []

    if not disabled_rules:
        return True

    if not isinstance(disabled_rules, list):
        logging.error(f"Error: 'disabled_rules' in .beman-tidy.yaml must be a list, but got {type(disabled_rules).__name__}.")
        return False

    for entry in disabled_rules:
        if not isinstance(entry, str):
            logging.error(f"Error: Invalid entry in 'disabled_rules': {entry}. Must be a string.")
            return False

    return True


def get_disabled_rules(repo_info, known_rule_names):
    """
    Get the expanded set of disabled rule names from the configuration.
    Resolves glob patterns against the known rule names.
    Returns an empty set if no disabled_rules are configured.

    @param repo_info: The repository info dict containing the config.
    @param known_rule_names: A list/set of all known rule names to match against.
    @return: A set of rule names to disable.
    """
    config = repo_info.get("config", {})
    raw_patterns = config.get("disabled_rules") or []
    if not raw_patterns:
        return set()

    all_matched = set()
    for pattern in raw_patterns:
        if "*" in pattern:
            # Expand glob pattern
            matched = {name for name in known_rule_names if fnmatch.fnmatchcase(name, pattern)}
            if not matched:
                logging.warning(f"Warning: disabled_rules pattern '{pattern}' does not match any known rule. Skipping.")
            else:
                all_matched.update(matched)
        else:
            # Exact match
            if pattern in known_rule_names:
                all_matched.add(pattern)
            else:
                logging.warning(f"Warning: disabled_rules pattern '{pattern}' does not match any known rule. Skipping.")

    return all_matched


def warn_unknown_rule_ignored_paths(repo_info, known_rule_names):
    """Report unmatched patterns once, before checks start scanning files."""
    for pattern in repo_info.get("config", {}).get("rule_ignored_paths", {}):
        if not any(fnmatch.fnmatchcase(name, pattern) for name in known_rule_names):
            logging.warning(
                "Warning: rule_ignored_paths pattern '%s' does not match any known rule. Skipping.",
                pattern,
            )


def is_rule_disabled(rule_name, disabled_rules):
    """
    Check if a specific rule name is in the set of disabled rules.
    """
    return rule_name in disabled_rules


def get_default_config_path():
    """
    Returns the path to the default configuration file.
    """
    return Path(__file__).parent.parent.parent / ".beman-standard.yaml"


def load_repo_config(repo_path, config_path=None):
    """
    Load the configuration file.
    """
    # Load default configuration
    default_config_path = get_default_config_path()
    with default_config_path.open('r') as f:
        default_config = yaml.safe_load(f) or {}

    # Determine user config path
    if config_path:
        user_config_path = Path(config_path)
    else:
        user_config_path = Path(repo_path) / ".beman-tidy.yaml"

    # Load user configuration if it exists
    user_config = {}
    if user_config_path.exists():
        try:
            with open(user_config_path, "r") as f:
                user_config = yaml.safe_load(f) or {}
        except Exception as e:
            logging.error(f"Error loading user configuration from '{user_config_path}': {e}")
            sys.exit(1)
    elif config_path:
        logging.error(f"Error: Configuration file specified not found at '{config_path}'")
        sys.exit(1)

    # Merge configurations
    merged_config = default_config.copy()
    merged_config.update(user_config)

    if not validate_config(merged_config):
        sys.exit(1)

    return merged_config


class _RuleIgnoreMatcher(ignore.IgnoreMatcher):
    """Apply additional exclusions without changing the cached repository matcher."""

    def __init__(self, base, patterns):
        self.base = base
        super().__init__(base.root, [(".", GitIgnoreSpec.from_lines(patterns))])

    def is_ignored(self, relative_path, is_dir=None):
        return self.base.is_ignored(relative_path, is_dir) or super().is_ignored(
            relative_path, is_dir
        )


@lru_cache(maxsize=128)
def _get_rule_ignore_matcher(base, patterns):
    # Batch checks also call should_skip for each file they discover.
    return _RuleIgnoreMatcher(base, patterns)


def get_ignore_matcher(repo_info, rule_name=None):
    """
    Returns the IgnoreMatcher for the repository, combining the built-in ignores,
    the configured 'ignored_paths' and - unless 'use_gitignore' is false - the
    .gitignore files of the repository. Matching rules add exclusions independently.
    """
    config = repo_info.get("config", {})
    base = ignore.get_ignore_matcher(
        repo_info.get("top_level", "."),
        config.get("ignored_paths") or [],
        config.get("use_gitignore", DEFAULT_USE_GITIGNORE),
    )
    if rule_name is None:
        return base

    patterns = tuple(
        path
        for rule, paths in config.get("rule_ignored_paths", {}).items()
        if fnmatch.fnmatchcase(rule_name, rule)
        for path in paths
    )
    return _get_rule_ignore_matcher(base, patterns) if patterns else base


def is_ignored(repo_info, relative_path, is_dir=None, rule_name=None):
    """
    Check if a given path is ignored by the configuration.
    A path can be a file or a directory.
    If a directory is ignored, all its children are also ignored.

    @param is_dir: Whether the path is a directory. Determined from disk when None.
    """
    return get_ignore_matcher(repo_info, rule_name).is_ignored(relative_path, is_dir=is_dir)
