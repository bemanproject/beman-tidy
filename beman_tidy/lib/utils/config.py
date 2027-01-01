#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

import re
import sys
import yaml
import logging

from functools import lru_cache
from pathlib import Path
from pathspec import GitIgnoreSpec
from beman_tidy.lib.utils import ignore
from beman_tidy.lib.utils.logger_config import setup_logging

setup_logging()

IGNORED_PATHS_KEY = "ignored_paths"
DISABLED_RULES_KEY = "disabled_rules"
USE_GITIGNORE_KEY = "use_gitignore"

ALL_LINES = range(1, sys.maxsize)

# A path followed by a line or a range of lines, e.g. "include/a.hpp:139" or "include/a.hpp:139-140".
PATH_WITH_LINES_RE = re.compile(r"(?P<path>.+):(?P<first>\d+)(?:-(?P<last>\d+))?")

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

        path, lines = split_lines(path)
        if not lines or lines.start < 1:
            logging.error(f"Error: Invalid lines for '{path}' in .beman-tidy.yaml. Must be <first>-<last>, starting from 1.")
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
        if not any(_matches_rule(name, (pattern.removeprefix("!"),)) for name in known_rule_names):
            logging.warning(f"Warning: {key} pattern '{pattern}' does not match any known rule. Skipping.")

    return {name for name in known_rule_names if _matches_rule(name, tuple(patterns))}


def is_rule_disabled(rule_name, disabled_rules):
    """
    Check if a specific rule name is in the set of disabled rules.
    """
    return rule_name in disabled_rules


@lru_cache(maxsize=None)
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


@lru_cache(maxsize=None)
def split_lines(entry):
    """
    Split an entry into its path and the lines of it, which are ALL_LINES when it names none.
    """
    match = PATH_WITH_LINES_RE.fullmatch(entry)
    if match is None:
        return entry, ALL_LINES

    first = int(match["first"])
    last = int(match["last"] or first)
    return match["path"], range(first, last + 1)


def get_line_ranges(repo_info):
    """
    Get the ranges of lines that the configuration names, of any file.
    """
    ranges = [split_lines(path)[1] for path, _ in _get_ignore_entries(repo_info.get("config", {}))]
    return [lines for lines in ranges if lines != ALL_LINES]


def get_ignore_patterns(repo_info, line=None):
    """
    Get the patterns that decide if the rule in repo_info ignores a line, or a whole file when line is None.
    Later overrides earlier (like in gitignore).
    """
    patterns = []
    for entry, rules in _get_ignore_entries(repo_info.get("config", {})):
        path, lines = split_lines(entry)
        if line is not None:
            matches_line = line in lines
        else:
            # A file is not ignored as a whole if some of its lines are checked.
            matches_line = lines == ALL_LINES or path.startswith("!")

        if matches_line and (rules is None or _matches_rule(repo_info.get("rule_name"), tuple(rules))):
            patterns.append(path)
    return patterns


def get_rule_repo_info(repo_info, rule_name):
    """
    Get the repository info as seen by a rule.
    """
    return {**repo_info, "rule_name": rule_name}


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

    if get_line_ranges({"config": user_config}):
        logging.warning(
            "Warning: .beman-tidy.yaml ignores lines by number. We recommend that you use 'beman-tidy off' and 'beman-tidy on' "
            "comments instead, as they move with the code they're supposed to be ignoring checks on."
        )

    # Merge configurations: the user's ignored paths extend the default ones
    merged_config = default_config.copy()
    merged_config.update(user_config)
    merged_config[IGNORED_PATHS_KEY] = default_config[IGNORED_PATHS_KEY] + (user_config.get(IGNORED_PATHS_KEY) or [])

    return merged_config


def get_ignore_matcher(repo_info, line=None):
    """
    Returns the IgnoreMatcher for the repository, combining the built-in ignores,
    the configured 'ignored_paths' and - unless 'use_gitignore' is false - the
    .gitignore files of the repository.

    @param line: The number of the line to match, or None for whole files.
    """
    config = repo_info.get("config", {})
    return ignore.get_ignore_matcher(
        repo_info.get("top_level", "."),
        get_ignore_patterns(repo_info, line),
        config.get(USE_GITIGNORE_KEY, DEFAULT_USE_GITIGNORE),
    )


def is_ignored(repo_info, relative_path, is_dir=None, line=None):
    """
    Check if a given path, or only a line of it, is ignored by the configuration.
    A path can be a file or a directory.
    If a directory is ignored, all its children are also ignored.

    @param is_dir: Whether the path is a directory. Determined from disk when None.
    @param line: The number of the line to check, or None for the whole path.
    """
    return get_ignore_matcher(repo_info, line).is_ignored(relative_path, is_dir=is_dir)
