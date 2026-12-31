#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

import sys
import yaml
import logging

from pathlib import Path
from pathspec import GitIgnoreSpec
from beman_tidy.lib.utils import ignore
from beman_tidy.lib.utils.logger_config import setup_logging

setup_logging()

IGNORED_PATHS_KEY = "ignored_paths"
DISABLED_RULES_KEY = "disabled_rules"
USE_GITIGNORE_KEY = "use_gitignore"

# .gitignore is honored unless the repository configuration opts out.
DEFAULT_USE_GITIGNORE = True

def validate_config(config):
    """
    Validate the repository configuration.
    Ensures mandatory files are not ignored.
    Returns True if valid, False otherwise.
    """
    ignored_paths = config.get(IGNORED_PATHS_KEY)
    if ignored_paths is None:
        ignored_paths = []

    if not isinstance(ignored_paths, list):
        logging.error(f"Error: '{IGNORED_PATHS_KEY}' in .beman-tidy.yaml must be a list, but got {type(ignored_paths).__name__}.")
        return False

    for entry in ignored_paths:
        if isinstance(entry, dict) and not _validate_mapping(entry, IGNORED_PATHS_KEY):
            return False

    if not _validate_disabled_rules(config):
        return False

    mandatory_files = {"README.md", "LICENSE"}

    for path, _ in _get_ignore_entries(config):
        if not isinstance(path, str):
            logging.error(f"Error: Invalid entry in '{IGNORED_PATHS_KEY}': {path}. Must be a string.")
            return False

        clean_path = path.rstrip("/")
        # Check for exact match
        if clean_path in mandatory_files:
            logging.error(f"Error: Cannot ignore mandatory file '{clean_path}' in .beman-tidy.yaml")
            return False
        
        # Check if ignoring root directory
        if clean_path == "." or clean_path == "":
            logging.error("Error: Cannot ignore root directory in .beman-tidy.yaml")
            return False
             
    if not _validate_use_gitignore(config):
        return False

    return True


def _validate_mapping(entry, key):
    """
    Validate an entry of 'ignored_paths' or 'disabled_rules' that maps names to lists of names.
    Returns True if valid, False otherwise.
    """
    for names in entry.values():
        if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
            logging.error(f"Error: Invalid entry in '{key}': {entry}. Must map to a list of strings.")
            return False
    return True


def _validate_use_gitignore(config):
    """
    Validate the 'use_gitignore' configuration.
    Returns True if valid, False otherwise.
    """
    use_gitignore = config.get(USE_GITIGNORE_KEY)
    if use_gitignore is None:
        return True

    if not isinstance(use_gitignore, bool):
        logging.error(f"Error: '{USE_GITIGNORE_KEY}' in .beman-tidy.yaml must be a boolean, but got {type(use_gitignore).__name__}.")
        return False

    return True


def _validate_disabled_rules(config):
    """
    Validate the 'disabled_rules' configuration.
    Returns True if valid, False otherwise.
    """
    disabled_rules = config.get(DISABLED_RULES_KEY)
    if disabled_rules is None:
        disabled_rules = []

    if not disabled_rules:
        return True

    if not isinstance(disabled_rules, list):
        logging.error(f"Error: '{DISABLED_RULES_KEY}' in .beman-tidy.yaml must be a list, but got {type(disabled_rules).__name__}.")
        return False

    for entry in disabled_rules:
        if isinstance(entry, dict):
            if not _validate_mapping(entry, DISABLED_RULES_KEY):
                return False
        elif not isinstance(entry, str):
            logging.error(f"Error: Invalid entry in '{DISABLED_RULES_KEY}': {entry}. Must be a string.")
            return False

    return True


def get_disabled_rules(repo_info, known_rule_names):
    """
    Get the expanded set of disabled rule names from the configuration.
    Resolves glob patterns against the known rule names.
    Later overrides earlier (like in gitignore).
    Warns about the rule names in 'ignored_paths' and 'disabled_rules' that match no known rule.
    Returns an empty set if no disabled_rules are configured.

    @param repo_info: The repository info dict containing the config.
    @param known_rule_names: A list/set of all known rule names to match against.
    @return: A set of rule names to disable.
    """
    config = repo_info.get("config", {})
    patterns = [pattern for pattern in config.get(DISABLED_RULES_KEY) or [] if isinstance(pattern, str)]
    keyed_patterns = [(DISABLED_RULES_KEY, pattern) for pattern in patterns]
    for key in (IGNORED_PATHS_KEY, DISABLED_RULES_KEY):
        keyed_patterns += [(key, rule) for _, rules in _get_ignore_entries({key: config.get(key)}) for rule in rules or []]

    for key, pattern in dict.fromkeys(keyed_patterns):
        if not any(_matches_rule(name, [pattern.removeprefix("!")]) for name in known_rule_names):
            logging.warning(f"Warning: {key} pattern '{pattern}' does not match any known rule. Skipping.")

    return {name for name in known_rule_names if _matches_rule(name, patterns)}


def is_rule_disabled(rule_name, disabled_rules):
    """
    Check if a specific rule name is in the set of disabled rules.
    """
    return rule_name in disabled_rules


def _matches_rule(rule_name, patterns):
    """
    Check if a rule name matches the given rule names or patterns, in .gitignore syntax.
    """
    return rule_name is not None and GitIgnoreSpec.from_lines(patterns).match_file(rule_name)


def _get_ignore_entries(config):
    """
    Get 'ignored_paths' and the paths of 'disabled_rules' as one ordered list of (path, rules),
    where rules is None for a path ignored by all rules.
    """
    entries = []
    for entry in config.get(IGNORED_PATHS_KEY) or []:
        if isinstance(entry, dict):
            entries.extend(entry.items())
        else:
            entries.append((entry, None))

    for entry in config.get(DISABLED_RULES_KEY) or []:
        if isinstance(entry, dict):
            for rule, paths in entry.items():
                entries.extend((path, [rule]) for path in paths)
    return entries


def get_ignored_paths(config, rule_name=None):
    """
    Get the paths ignored for a rule. Later overrides earlier (like in gitignore).
    """
    return [path for path, rules in _get_ignore_entries(config) if rules is None or _matches_rule(rule_name, rules)]


def get_rule_repo_info(repo_info, rule_name):
    """
    Get the repository info as seen by a rule, with 'ignored_paths' resolved for that rule.
    """
    config = repo_info.get("config", {})
    disabled_rules = [rule for rule in config.get(DISABLED_RULES_KEY) or [] if isinstance(rule, str)]
    rule_config = {**config, IGNORED_PATHS_KEY: get_ignored_paths(config, rule_name), DISABLED_RULES_KEY: disabled_rules}
    return {**repo_info, "config": rule_config}


def get_default_config_path():
    """
    Returns the path to the default configuration file.
    """
    return Path(__file__).parent.parent.parent / ".beman-tidy.yaml"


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

    if not validate_config(user_config):
        sys.exit(1)

    # Merge configurations: the user's ignored paths extend the default ones
    merged_config = default_config.copy()
    merged_config.update(user_config)
    merged_config[IGNORED_PATHS_KEY] = default_config[IGNORED_PATHS_KEY] + (user_config.get(IGNORED_PATHS_KEY) or [])

    return merged_config


def get_ignore_matcher(repo_info):
    """
    Returns the IgnoreMatcher for the repository, combining the built-in ignores,
    the configured 'ignored_paths' and - unless 'use_gitignore' is false - the
    .gitignore files of the repository.
    """
    config = repo_info.get("config", {})
    return ignore.get_ignore_matcher(
        repo_info.get("top_level", "."),
        get_ignored_paths(config),
        config.get(USE_GITIGNORE_KEY, DEFAULT_USE_GITIGNORE),
    )


def is_ignored(repo_info, relative_path, is_dir=None):
    """
    Check if a given path is ignored by the configuration.
    A path can be a file or a directory.
    If a directory is ignored, all its children are also ignored.

    @param is_dir: Whether the path is a directory. Determined from disk when None.
    """
    return get_ignore_matcher(repo_info).is_ignored(relative_path, is_dir=is_dir)
