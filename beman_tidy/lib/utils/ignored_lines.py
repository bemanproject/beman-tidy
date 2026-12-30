#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

from difflib import SequenceMatcher
from itertools import pairwise

import cmake_parser

from .config import get_line_ranges, is_ignored

CMAKE_BLOCK_STARTS = {"block", "foreach", "function", "if", "macro", "while"}
CMAKE_BLOCK_ENDS = {f"end{name}" for name in CMAKE_BLOCK_STARTS}


def _split(text):
    return text.removesuffix("\n").split("\n")


def _get_cmake_line_groups(text):
    """
    Get the sets of lines of a CMake file that can only be ignored together, as it cannot be parsed without a part of one:
    the lines of a command or a comment, and the commands that open, divide and close the same block.
    """
    try:
        nodes = list(cmake_parser.parser.parse_raw(text))
    except cmake_parser.error.CMakeParseError:
        return []

    groups = []
    open_blocks = []
    for node in nodes:
        lines = set(range(node.line, node.line + text[node.span].count("\n") + 1))
        groups.append(lines)

        name = getattr(node, "identifier", "").lower()
        if name in CMAKE_BLOCK_STARTS:
            open_blocks.append(lines)
        elif open_blocks and name in CMAKE_BLOCK_ENDS | {"else", "elseif"}:
            open_blocks[-1].update(lines)
            if name in CMAKE_BLOCK_ENDS:
                open_blocks.pop()
    return groups


def get_ignored_lines(repo_info, relative_path, text):
    """
    Get the numbers of the ignored lines of a file.
    """
    # The same patterns apply to all the lines between two bounds, so the first one decides for the others.
    end = len(_split(text)) + 1
    bounds = {1, end, *(bound for lines in get_line_ranges(repo_info) for bound in (lines.start, lines.stop) if bound < end)}
    ignored_lines = set()
    for start, stop in pairwise(sorted(bounds)):
        if is_ignored(repo_info, relative_path, is_dir=False, line=start):
            ignored_lines.update(range(start, stop))

    if ignored_lines and (relative_path.name == "CMakeLists.txt" or relative_path.suffix == ".cmake"):
        groups = _get_cmake_line_groups(text)
        # Commands can share a line, so ignoring one group can reach another.
        while partly_ignored := [lines for lines in groups if lines & ignored_lines and not lines <= ignored_lines]:
            ignored_lines.update(*partly_ignored)
    return ignored_lines


def are_all_lines_ignored(repo_info, relative_path, text):
    """
    Check if no line of a file is left to check.
    """
    return len(get_ignored_lines(repo_info, relative_path, text)) == len(_split(text))


def strip_ignored_lines(repo_info, relative_path, text):
    """
    Empty the ignored lines of a file. The other ones keep their numbers.
    """
    ignored_lines = get_ignored_lines(repo_info, relative_path, text)
    if not ignored_lines:
        return text
    return "\n".join("" if number in ignored_lines else line for number, line in enumerate(text.split("\n"), start=1))


def restore_ignored_lines(text, stripped_text, new_text):
    """
    Put the ignored lines of text back into new_text, a changed version of stripped_text.
    """
    lines, stripped_lines, new_lines = text.split("\n"), stripped_text.split("\n"), new_text.split("\n")
    result = []
    # The ignored lines are all empty here, so only the other lines can tell which parts are the same.
    matcher = SequenceMatcher(lambda line: not line, stripped_lines, new_lines, autojunk=False)
    for tag, start, stop, new_start, new_stop in matcher.get_opcodes():
        if tag == "equal":
            result += lines[start:stop]
        else:
            empty_lines = iter([line for line, stripped in zip(lines[start:stop], stripped_lines[start:stop]) if not stripped])
            result += [line or next(empty_lines, "") for line in new_lines[new_start:new_stop]]
            result += filter(None, empty_lines)
    return "\n".join(result)
