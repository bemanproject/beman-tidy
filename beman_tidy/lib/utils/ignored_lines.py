#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

import re
from difflib import SequenceMatcher
from itertools import pairwise

import cmake_parser

from .config import get_line_ranges, is_ignored
from .file import get_cpp_extensions
from .ignore import MANDATORY_PATHS

CMAKE_BLOCK_STARTS = {"block", "foreach", "function", "if", "macro", "while"}
CMAKE_BLOCK_ENDS = {f"end{name}" for name in CMAKE_BLOCK_STARTS}

# The literals, numbers and names are only matched to skip the "//", "/*" and quotes inside them.
CPP_TOKEN_RE = re.compile(
    r'''
    (?P<comment> //(?:\\\n|[^\n])* | /\*.*?(?:\*/|\Z) )
    | (?:u8|[uUL])?R"(?P<delimiter>[^\s()\\]{0,16})\(.*?\)(?P=delimiter)"
    | "(?:\\.|[^"\\\n])*"
    | '(?:\\.|[^'\\\n])*'
    | \d[\w.']*
    | [^\W\d]\w*
    ''',
    re.DOTALL | re.VERBOSE,
)
HASH_COMMENT_RE = re.compile(r"(?<!#)(?P<comment># beman-tidy .*)")
# The same forms as in clang-format: only a line comment can have a reason, after a ":".
OFF_ON_COMMENT_RE = re.compile(r"(?://|#) beman-tidy (?P<line>off|on)(?::.*|\s*)|/\* beman-tidy (?P<block>off|on) \*/", re.DOTALL)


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


def _get_commented_parts(relative_path, text):
    """
    Get the positions where the parts of a file start and stop, from a 'beman-tidy off' comment to the next
    'beman-tidy on' one, or to the end of the file.
    """
    if "beman-tidy off" not in text or relative_path.as_posix() in MANDATORY_PATHS:
        return []

    token_re = CPP_TOKEN_RE if relative_path.suffix in get_cpp_extensions() else HASH_COMMENT_RE
    parts = []
    off_start = None
    for token in token_re.finditer(text):
        comment = OFF_ON_COMMENT_RE.fullmatch(token["comment"] or "")
        if not comment:
            continue
        is_off = (comment["line"] or comment["block"]) == "off"
        if is_off and off_start is None:
            off_start = token.start()
        elif not is_off and off_start is not None:
            parts.append((off_start, token.end()))
            off_start = None
    if off_start is not None:
        parts.append((off_start, len(text)))
    return parts


def _split_parts(text, parts):
    """
    Split each line of a file into what is outside the parts and what is inside them.
    """
    def get_line_breaks(start, stop):
        return "\n" * text.count("\n", start, stop)

    outside = inside = ""
    end = 0
    for start, stop in parts:
        # A comment counts as a space in C++, so the code around it must not be joined.
        outside += text[end:start] + (get_line_breaks(start, stop) or " ")
        inside += get_line_breaks(end, start) + text[start:stop]
        end = stop
    outside += text[end:]
    inside += get_line_breaks(end, len(text))
    return outside.split("\n"), inside.split("\n")


def get_ignored_lines(repo_info, relative_path, text):
    """
    Get the numbers of the lines of a file that are ignored as a whole.
    """
    end = len(_split(text)) + 1
    parts = _get_commented_parts(relative_path, text)
    checked_lines, _ = _split_parts(text, parts)
    ignored_lines = set()
    for start, stop in parts:
        first, last = (text.count("\n", 0, position) + 1 for position in (start, stop))
        ignored_lines.update(line for line in range(first, min(last + 1, end)) if not checked_lines[line - 1].strip())

    # The same patterns apply to all the lines between two bounds, so the first one decides for the others.
    bounds = {1, end, *(bound for lines in get_line_ranges(repo_info) for bound in (lines.start, lines.stop) if bound < end)}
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
    Empty the ignored lines of a file, and remove the ignored parts of the other ones. The lines keep their numbers.
    """
    ignored_lines = get_ignored_lines(repo_info, relative_path, text)
    checked_lines, _ = _split_parts(text, _get_commented_parts(relative_path, text))
    return "\n".join("" if number in ignored_lines else line for number, line in enumerate(checked_lines, start=1))


def restore_ignored_lines(relative_path, text, stripped_text, new_text):
    """
    Put the ignored lines of text back into new_text, a changed version of stripped_text.
    The ignored part of a line that changed gets its own line.
    """
    lines, stripped_lines, new_lines = text.split("\n"), stripped_text.split("\n"), new_text.split("\n")
    _, ignored_parts = _split_parts(text, _get_commented_parts(relative_path, text))
    result = []
    # The ignored lines are all empty here, so only the other lines can tell which parts are the same.
    matcher = SequenceMatcher(lambda line: not line, stripped_lines, new_lines, autojunk=False)
    for tag, start, stop, new_start, new_stop in matcher.get_opcodes():
        if tag == "equal":
            result += lines[start:stop]
        else:
            ignored_lines = iter([
                part if stripped else line
                for line, stripped, part in zip(lines[start:stop], stripped_lines[start:stop], ignored_parts[start:stop])
                if part or not stripped
            ])
            result += [line or next(ignored_lines, "") for line in new_lines[new_start:new_stop]]
            result += filter(None, ignored_lines)
    return "\n".join(result)
