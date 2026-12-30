#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

from abc import ABC
import logging
from pathlib import Path

from ..system.registry import get_beman_standard_check_name_by_class
from ...utils.config import get_line_ranges, get_rule_repo_info, is_ignored
from ...utils.ignored_lines import are_all_lines_ignored, restore_ignored_lines, strip_ignored_lines
from ...utils.string import (
    red_color,
    yellow_color,
    gray_color,
    blue_color,
    no_color,
)


class BaseCheck(ABC):
    """
    Base class for checks.
    This class is not meant to be used directly, it is meant to be subclassed.
    E.g., check for repository name, check for changelog, check for license, etc.


    Notes: If should_skip() is True, check()/fix() are not called,
    thus an implementation is not required in the derived class.
    """

    def __init__(self, repo_info, beman_standard_check_config, name=None):
        """
        Create a new check instance.
        """

        # check name - e.g. "readme.title"
        self.name = (
            name
            if name is not None
            else get_beman_standard_check_name_by_class(self.__class__)
        )
        assert self.name is not None, (
            f"Check name not found for class: {self.__class__.__name__}"
        )

        # save the check config
        self.config = (
            beman_standard_check_config[self.name]
            if "internal." not in self.name
            else None
        )

        # set a type - e.g. "Requirement" or "Recommendation"
        self.type = (
            beman_standard_check_config[self.name]["type"]
            if "internal." not in self.name
            else "Requirement"
        )
        assert self.type in ["Requirement", "Recommendation"], (
            f"Invalid check type: {self.type} for check = {self.name}."
        )

        # set the full-text body - e.g. "The README.md should begin ..."
        self.full_text_body = (
            beman_standard_check_config[self.name]["full_text_body"]
            if "internal." not in self.name
            else ""
        )
        assert self.full_text_body is not None

        # set repo info
        self.repo_info = get_rule_repo_info(repo_info, self.name)
        assert "name" in repo_info
        self.repo_name = repo_info["name"]
        # short_name = repo name from remote URL (upstream/origin); use it for library name and paths
        self.short_name = repo_info.get("short_name", repo_info["name"])
        assert "top_level" in repo_info
        self.repo_path = Path(repo_info["top_level"])
        assert self.repo_path is not None
        self.library_name = f"beman.{self.short_name}"
        assert self.library_name is not None
        self.library_alias = f"beman::{self.short_name}"
        assert self.library_alias is not None

        # set beman library maturity model
        beman_library_maturity_model = beman_standard_check_config[
            "readme.library_status"
        ]
        assert "values" in beman_library_maturity_model
        assert len(beman_library_maturity_model["values"]) == 4
        self.beman_library_maturity_model = beman_library_maturity_model["values"]

        self.log_enabled = False
        self._log_level = None  # lazily initialized
        self._is_resolving_log_level = False

    @property
    def log_level(self):
        if self._log_level is None:
            self._is_resolving_log_level = True
            try:
                self._log_level = (
                    "skipped"
                    if self.should_skip()
                    else "error"
                    if self.type == "Requirement"
                    else "warning"
                )
            finally:
                self._is_resolving_log_level = False
        return self._log_level

    @log_level.setter
    def log_level(self, value):
        self._log_level = value

    def should_skip(self):
        """
        Returns True if the check should be skipped.
        If should_skip(), the pipeline will skip the check and not run pre_check(), check() and fix().
        """
        return False

    def _get_relative_path(self, path):
        return path.relative_to(self.repo_path) if path.is_relative_to(self.repo_path) else path

    def is_ignored(self, path):
        """
        Check if a path of the repository is ignored, or if all the lines of the file are.
        """
        relative_path = self._get_relative_path(path)
        if is_ignored(self.repo_info, relative_path):
            return True
        if not get_line_ranges(self.repo_info) or not path.is_file():
            return False
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return False
        return are_all_lines_ignored(self.repo_info, relative_path, text)

    def find_files(self, directory, pattern="*"):
        """
        Find the files under a directory that are not ignored.
        """
        return (path for path in directory.rglob(pattern) if path.is_file() and not self.is_ignored(path))

    def exists(self, path):
        """
        Check if a file exists and is not ignored, or if a directory has such files.
        """
        return any(self.find_files(path)) if path.is_dir() else path.exists() and not self.is_ignored(path)

    def read_file(self, path, errors="replace"):
        """
        Read a file without its ignored lines.
        """
        text = path.read_text(encoding="utf-8", errors=errors)
        return strip_ignored_lines(self.repo_info, self._get_relative_path(path), text)

    def write_file(self, path, content):
        """
        Write a file and keep its ignored lines.
        """
        if get_line_ranges(self.repo_info) and path.exists():
            text = path.read_text(encoding="utf-8")
            stripped_text = strip_ignored_lines(self.repo_info, self._get_relative_path(path), text)
            content = restore_ignored_lines(text, stripped_text, content)

        path.write_text(content, encoding="utf-8")

    def pre_check(self):
        """
        Pre-checks if this rule is properly initialized.
        Usually, this is internal use only.

        Note: This method is internally called by the framework.
        """
        if self.name is None:
            self.log("The name is not set.")
            return False

        if self.repo_name is None:
            self.log(f"The repo_name is not set for check = {self.name}.")
            return False

        if not self.repo_path:
            self.log(f"The repo_path is not set for check = {self.name}.")
            return False

        return True

    def check(self):
        """
        Checks if the Beman Standard check is already applied.
        - If it is applied, this method should return True.
        - Otherwise, it returns False, and self.fix() must be able to fix the issue.

        Note: This method must be implemented in the derived class only if should_skip() is False.
        """
        assert False, (
            "This method must be implemented in the derived class if should_skip() is False."
        )

    def fix(self):
        """
        Fixes the issue if the Beman Standard is not applied.
        - If the check is already applied, this method is a no-op and should return True.
        - Otherwise, it will try to apply the check inplace. Returns the status of the fix attempt.

        Note: This method must be implemented in the derived class only if should_skip() is False.
        The subclasses might not implement more than a stub if the fix method
        is too challenging to implement or does not make sense.
        """
        assert False, (
            "This method must be implemented in the derived class if should_skip() is False."
        )

    def convert_to_requirement(self):
        """
        Converts the check from Recommendation to Requirement.
        """
        assert self.type == "Recommendation", (
            f"Cannot convert check {self.name} to Requirement."
        )
        self.type = "Requirement"
        self.log_level = "error"

    def log(self, message, enabled=True, log_level=None):
        """
        Logs a message with the check's log level.
        E.g., [warning][file.names]: File name "${name}" does not follow the snake_case naming convention.
        E.g., [error][toplevel.cmake]: The file 'CMakeLists.txt' does not exist.
        """

        if self.log_enabled and enabled:
            if log_level:
                level = log_level
            elif self._is_resolving_log_level:  # if it hasn't been initialized yet
                level = "info"
            else:
                level = self.log_level

            color = (
                red_color
                if level == "error"
                else yellow_color
                if level == "warning"
                else gray_color
                if level == "skipped"
                else blue_color
                if level == "info"
                else no_color
            )

            logging.info(f"[{color}{level}{no_color}][{self.name}]: {message}")
