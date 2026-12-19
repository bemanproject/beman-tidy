#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

import pytest

from beman_tidy.lib.utils.config import (
    get_ignore_matcher,
    is_ignored,
    validate_config,
    warn_unknown_rule_ignored_paths,
)


@pytest.mark.parametrize(
    "entries",
    [None, [], {1: []}, {"file.*": "vendor/"}, {"file.*": [1]}],
)
def test_invalid_mapping(entries):
    assert not validate_config({"rule_ignored_paths": entries})


@pytest.mark.parametrize(
    "pattern", ["!a", "  !a", "README.md", "LICENSE/", ".", "./", "", "/"]
)
def test_invalid_exclusion(pattern):
    assert not validate_config({"rule_ignored_paths": {"file.*": [pattern]}})


def test_exact_rule(tmp_path):
    config = {"rule_ignored_paths": {"file.copyright": ["third_party/"]}}
    assert validate_config(config)
    repo = {"top_level": tmp_path, "config": config}
    path = "third_party/dep/source.hpp"
    assert is_ignored(repo, path, rule_name="file.copyright")
    assert not is_ignored(repo, path, rule_name="file.license_id")
    assert not is_ignored(repo, path)


def test_matching_rules_add_to_repository_ignores(tmp_path):
    (tmp_path / ".gitignore").write_text("generated/\n")
    config = {
        "ignored_paths": ["!vendor/"],
        "rule_ignored_paths": {"file.*": ["vendor/"], "*.copyright": ["*.md"]},
    }
    repo = {"top_level": tmp_path, "config": config}
    for name in ("file.copyright", "file.license_id"):
        matcher = get_ignore_matcher(repo, name)
        assert matcher.is_ignored("vendor/foo.hpp")
        assert matcher.is_ignored("generated/foo.hpp")
        assert not matcher.is_ignored("README.md")
    assert is_ignored(repo, "notes.md", rule_name="file.copyright")
    assert not is_ignored(repo, "notes.md", rule_name="file.license_id")


@pytest.mark.parametrize("unknown", ["file.typo", "typo.*"])
def test_unknown_rule_warns_once(tmp_path, caplog, unknown):
    config = {"rule_ignored_paths": {unknown: ["vendor/"]}}
    repo = {"top_level": tmp_path, "config": config}
    names = ["file.copyright", "file.license_id"]
    warn_unknown_rule_ignored_paths(repo, names)
    for name in names:
        assert not is_ignored(repo, "vendor/foo.hpp", rule_name=name)
    assert caplog.text.count(unknown) == 1
