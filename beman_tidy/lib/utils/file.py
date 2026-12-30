#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

import os
from pathlib import Path
from .comments import determine_comment_type
from .ignore import DEFAULT_IGNORE_PATTERNS, IgnoreMatcher, get_ignore_matcher


def get_repo_ignorable_subdirectories():
    """
    Returns a set of common build and IDE directories to ignore.
    """
    return set(DEFAULT_IGNORE_PATTERNS)


def get_cpp_header_extensions():
    """
    Returns a set of common C++ header file extensions.
    """
    return {".hpp", ".h", ".hxx", ".hh"}


def get_cpp_source_extensions():
    """
    Returns a set of common C++ source file extensions.
    """
    return {".cpp", ".cxx", ".cc", ".c", ".cppm"}


def get_cpp_extensions():
    """
    Returns a set of common C++ source and header file extensions.
    """
    return get_cpp_header_extensions() | get_cpp_source_extensions()


def get_non_cpp_extensions():
    """
    Returns a set of common build, script and configuration file extensions.
    """
    return {".cmake", ".py", ".sh", ".yml", ".yaml"}


def get_commentable_extensions():
    """
    Returns a set of file extensions that can contain a comment.
    """
    return get_cpp_extensions() | get_non_cpp_extensions()


def _as_matcher(ignores, repo_path):
    """
    Accept either an IgnoreMatcher or a plain iterable of ignore patterns.
    """
    if isinstance(ignores, IgnoreMatcher):
        return ignores

    if ignores is None:
        ignores = get_repo_ignorable_subdirectories()

    # In gitignore syntax the later of two matching patterns wins, so order is
    # part of the meaning. A set has none: sorting it is fine for plain
    # patterns, but it would put every "!" negation first (it sorts before
    # letters) and silently defeat them. Unordered input may not hold any.
    if isinstance(ignores, (set, frozenset)):
        negations = sorted(p for p in ignores if str(p).startswith("!"))
        if negations:
            raise ValueError(
                "ignore patterns with '!' negations must be passed in order "
                f"(a list or tuple), not as a set: {negations}"
            )
        ignores = sorted(ignores)

    # An explicit list of patterns is the whole story: .gitignore is not added.
    return get_ignore_matcher(repo_path, ignores, use_gitignore=False)


def get_matched_paths(repo_path, extensions, ignores=None):
    """
    Get all files in the repository matching the given extensions.
    Ignores paths specified in 'ignores'.
    """
    repo_path = Path(repo_path)
    matcher = _as_matcher(ignores, repo_path)

    matched_files = []

    for root, dirs, files in os.walk(repo_path):
        rel_root = Path(root).relative_to(repo_path)

        for d in list(dirs):
            d_path = rel_root / d
            if matcher.is_ignored(d_path, is_dir=True):
                dirs.remove(d)

        for f in files:
            f_path = rel_root / f
            if f_path.suffix in extensions:
                if not matcher.is_ignored(f_path, is_dir=False):
                    matched_files.append(f_path)

    return sorted(list(set(matched_files)))


def get_cpp_files(repo_path, ignores=None):
    """
    Get all C++ source and header files in the repository.
    """
    return get_matched_paths(repo_path, get_cpp_extensions(), ignores=ignores)


def get_non_test_cpp_files(repo_path, ignores=None):
    """
    Get all C++ source and header files NOT under a tests/ directory.
    """
    all_files = get_cpp_files(repo_path, ignores=ignores)

    non_test_files = []
    for path in all_files:
        if "tests" not in path.parts:
            non_test_files.append(path)

    return non_test_files


def get_beman_include_headers(repo_path, ignores=None):
    """
    Get all header files in the repository under an include/beman directory.
    """
    all_headers = get_matched_paths(repo_path, get_cpp_header_extensions(), ignores=ignores)
    
    beman_headers = []
    for path in all_headers:
        try:
            parts = path.parts
            include_index = parts.index('include')
            if include_index + 1 < len(parts) and parts[include_index + 1] == 'beman':
                beman_headers.append(path)
        except ValueError:
            continue
            
    return beman_headers


COMMENTABLE_FILENAMES = {
    "CMakeLists.txt",
    "Dockerfile",
}


def get_commentable_files(repo_path, ignores=None):
    """
    Get all files that can contain a comment (and thus should have an SPDX identifier).
    Covers C++, CMake, Python, shell scripts, and YAML files.
    """
    repo_path = Path(repo_path)
    matcher = _as_matcher(ignores, repo_path)
    commentable_extensions = get_commentable_extensions()

    matched_files = []

    for root, dirs, files in os.walk(repo_path):
        rel_root = Path(root).relative_to(repo_path)

        for d in list(dirs):
            d_path = rel_root / d
            if matcher.is_ignored(d_path, is_dir=True):
                dirs.remove(d)

        for f in files:
            f_path = rel_root / f
            if f_path.suffix in commentable_extensions or f_path.name in COMMENTABLE_FILENAMES:
                if not matcher.is_ignored(f_path, is_dir=False):
                    matched_files.append(f_path)

    return sorted(list(set(matched_files)))


def get_cmakelists_files(repo_path, ignores=None):
    """
    Get all CMakeLists.txt files in the repository.
    """
    repo_path = Path(repo_path)
    matcher = _as_matcher(ignores, repo_path)

    matched_files = []

    for root, dirs, files in os.walk(repo_path):
        rel_root = Path(root).relative_to(repo_path)

        for d in list(dirs):
            if matcher.is_ignored(rel_root / d, is_dir=True):
                dirs.remove(d)

        if "CMakeLists.txt" in files:
            f_path = rel_root / "CMakeLists.txt"
            if not matcher.is_ignored(f_path, is_dir=False):
                matched_files.append(f_path)

    return sorted(matched_files)


def get_spdx_info(lines):
    """
    Helper to find the SPDX line index and the comment info.
    Returns (spdx_index, comment_info).

    If not found or invalid, returns (-1, None).
    """
    spdx_index = next(
        (i for i, line in enumerate(lines) if "SPDX-License-Identifier:" in line),
        -1
    )

    if spdx_index == -1:
        return -1, None

    comment_info = determine_comment_type(lines, spdx_index)
    return spdx_index, comment_info


def get_test_files(repo_path, ignores=None):
    """
    Get all C++ files in the tests/ directory.
    """
    all_cpp_files = get_cpp_files(repo_path, ignores=ignores)
    return [p for p in all_cpp_files if "tests" in p.parts]


def get_cmake_files(repo_path, ignores=None):
    """
    Get all CMake files in the repository: CMakeLists.txt files and *.cmake modules.
    """
    repo_path = Path(repo_path)
    matcher = _as_matcher(ignores, repo_path)

    matched_files = []

    for root, dirs, files in os.walk(repo_path):
        rel_root = Path(root).relative_to(repo_path)

        for d in list(dirs):
            d_path = rel_root / d
            if matcher.is_ignored(d_path, is_dir=True):
                dirs.remove(d)

        for f in files:
            f_path = rel_root / f
            if f_path.name == "CMakeLists.txt" or f_path.suffix == ".cmake":
                if not matcher.is_ignored(f_path, is_dir=False):
                    matched_files.append(f_path)

    return sorted(list(set(matched_files)))
