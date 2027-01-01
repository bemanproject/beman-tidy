# beman-tidy: The Codebase Bemanification Tool

<!-- markdownlint-disable-next-line line-length -->
![CI Tests](https://github.com/bemanproject/beman-tidy/actions/workflows/beman-tidy.yml/badge.svg)

<!--
SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
-->
`beman-tidy` is a tool aimed at Beman Project contributors to check (`--dry-run`)
and apply (`--fix-inplace`) the [Beman Standard](https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md)
to their repositories.

**Note `2025-06-07`:** The first iteration of the tool will not support `--fix-inplace` in order to
expedite adoption across the Beman Project.

## Installation

```shell
uv tool install beman-tidy
```

To update:

```shell
uv tool upgrade beman-tidy
```

Post-install sanity check:

```shell
beman-tidy --help
```

## Requirements

- Python 3.12+
- `uv` (Python package and project manager - [Installation](https://docs.astral.sh/uv/getting-started/installation/))

## Compatibility

- Linux
- macOS
- Windows

## Usage

- Display help:

```shell
$ beman-tidy --help
usage: beman-tidy [-h] [--version] [--fix-inplace | --no-fix-inplace] [--verbose | --no-verbose] [--require-all | --no-require-all] [--list-checks] [--checks CHECKS] [--config CONFIG]
                  repo_path

positional arguments:
  repo_path             path to the repository to check

options:
  -h, --help            show this help message and exit
  --version             show program's version number and exit
  --fix-inplace, --no-fix-inplace
                        try to automatically fix found issues
  --verbose, --no-verbose
                        print verbose output for each check
  --require-all, --no-require-all
                        all checks are required regardless of their type (e.g., all RECOMMENDATIONs become REQUIREMENTs)
  --list-checks         list all implemented checks
  --checks CHECKS       array of checks to run
  --config CONFIG       path to the configuration file (default: .beman-tidy.yaml in repo root)
```

- Run beman-tidy on the exemplar repository **(default: dry-run mode)**

```shell
# dry-run, require-all, non-verbose
$ beman-tidy --require-all /path/to/exemplar
Summary    Requirement:  18 checks passed, 1 checks failed, 5 checks skipped,  23 checks not implemented.
Summary Recommendation:  0 checks passed, 0 checks failed, 0 checks skipped,  0 checks not implemented.

Coverage    Requirement:  95.83% (23/24 checks passed).
Coverage Recommendation:   0.00% (0/0 checks passed).
Coverage          TOTAL:  95.83% (23/24 checks passed).

# dry-run, no-require-all, non-verbose
$ beman-tidy /path/to/exemplar
Summary    Requirement:  13 checks passed, 1 checks failed, 3 checks skipped,  9 checks not implemented.
Summary Recommendation:  5 checks passed, 0 checks failed, 2 checks skipped,  14 checks not implemented.

Coverage    Requirement:  66.67% (16/24 checks passed).
Coverage Recommendation: 100.00% (7/7 checks passed).
Coverage          TOTAL:  74.19% (23/31 checks passed).
```

or verbose mode without errors:

```shell
# dry-run, require-all, verbose mode - no errors
$ beman-tidy --require-all --verbose /path/to/exemplar
beman-tidy pipeline started ...

Running check [Requirement][license.approved] ...
[info           ][license.approved         ]: Valid Apache License - Version 2.0 with LLVM Exceptions found in LICENSE file.
	check [Requirement][license.approved] ... passed

Running check [Requirement][license.apache_llvm] ...
	check [Requirement][license.apache_llvm] ... passed

Running check [Requirement][license.criteria] ...
[skipped        ][license.criteria         ]: beman-tidy cannot actually check license.criteria. Please ignore this message if license.approved has passed. See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#licensecriteria for more information.
Running check [Requirement][license.criteria] ... skipped

...

Running check [Requirement][readme.title] ...
	check [Requirement][readme.title] ... passed

Running check [Requirement][readme.badges] ...
	check [Requirement][readme.badges] ... passed

Running check [Requirement][readme.implements] ...
	check [Requirement][readme.implements] ... passed

...

beman-tidy pipeline finished.

Summary    Requirement:  19 checks passed, 0 checks failed, 3 checks skipped,  23 checks not implemented.
Summary Recommendation:  0 checks passed, 0 checks failed, 2 checks skipped,  0 checks not implemented.

Coverage    Requirement: 100.00% (24/24 checks passed).
Coverage Recommendation:   0.00% (0/0 checks passed).
Coverage          TOTAL: 100.00% (24/24 checks passed).
```

or verbose mode with errors:

```shell
# dry-run, require-all, verbose mode - with errors
$ beman-tidy --require-all --verbose /path/to/exemplar
beman-tidy pipeline started ...

Running check [Requirement][license.approved] ...
[info           ][license.approved         ]: Valid Apache License - Version 2.0 with LLVM Exceptions found in LICENSE file.
	check [Requirement][license.approved] ... passed

Running check [Requirement][license.apache_llvm] ...
	check [Requirement][license.apache_llvm] ... passed

Running check [Requirement][license.criteria] ...
[skipped        ][license.criteria         ]: beman-tidy cannot actually check license.criteria. Please ignore this message if license.approved has passed. See https://github.com/bemanproject/beman/blob/main/docs/beman_standard.md#licensecriteria for more information.
Running check [Requirement][license.criteria] ... skipped

...

Running check [Requirement][readme.implements] ...
	check [Requirement][readme.implements] ... passed

Running check [Requirement][readme.library_status] ...
[error          ][readme.library_status    ]: The file '/Users/dariusn/dev/dn/git/Beman/exemplar/README.md' does not contain exactly one of the required statuses from ['**Status**: [Under development and not yet ready for production use.](https://github.com/bemanproject/beman/blob/main/docs/beman_library_maturity_model.md#under-development-and-not-yet-ready-for-production-use)', '**Status**: [Production ready. API may undergo changes.](https://github.com/bemanproject/beman/blob/main/docs/beman_library_maturity_model.md#production-ready-api-may-undergo-changes)', '**Status**: [Production ready. Stable API.](https://github.com/bemanproject/beman/blob/main/docs/beman_library_maturity_model.md#production-ready-stable-api)', '**Status**: [Retired. No longer maintained or actively developed.](https://github.com/bemanproject/beman/blob/main/docs/beman_library_maturity_model.md#retired-no-longer-maintained-or-actively-developed)']
	check [Requirement][readme.library_status] ... failed

...

beman-tidy pipeline finished.

Summary    Requirement:  18 checks passed, 1 checks failed, 3 checks skipped,  23 checks not implemented.
Summary Recommendation:  0 checks passed, 0 checks failed, 2 checks skipped,  0 checks not implemented.

Coverage    Requirement:  95.83% (23/24 checks passed).
Coverage Recommendation:   0.00% (0/0 checks passed).
Coverage          TOTAL:  95.83% (23/24 checks passed).
```

- Run beman-tidy on the exemplar repository (fix issues in-place):

```shell
beman-tidy --fix-inplace --verbose path/to/exemplar
```

## CI Usage (GitHub Actions)

This repository already includes a full workflow in `.github/workflows/beman-tidy.yml` covering linting,
tests, build/install, and running `beman-tidy` on `bemanproject/exemplar`.

## Configuration

`beman-tidy` attempts to read configuration for each source file from a `.beman-tidy.yaml` file located in the root of your repository. You can also specify a custom configuration file path using the `--config` option.

The following configuration options may be used in a `.beman-tidy.yaml` file:

- `ignored_paths` - A list of patterns for paths to be excluded from all checks.
  - Extends the default list in [`beman_tidy/.beman-tidy.yaml`](beman_tidy/.beman-tidy.yaml). A `!` entry re-includes a default path.
  - Entries use [`.gitignore` pattern syntax](https://git-scm.com/docs/gitignore#_pattern_format): wildcards (`*`, `?`, `[abc]`), `**` for spanning directories, a leading `/` to anchor a pattern to the repository root, a trailing `/` to match directories only, and a leading `!` to re-include a path.
  - To ignore a specific file, provide its full path relative to the repository root.
  - To ignore a directory, provide the path to that directory. This will ignore the directory itself and all files and subdirectories within it. A trailing slash (`/`) is optional.
  - A pattern without a `/` matches at any depth, so `detail` ignores every `detail` entry in the repository, while `/detail` only ignores the one in the root.
  - To ignore a path only for some rules, map it to a list of rule names or patterns (e.g., `file.*`).
  - To ignore only some lines of a file, add them after its path (e.g., `:139` or `:139-140`). An entry without lines ignores all of them.
    Prefer `// beman-tidy off` and `// beman-tidy on` comments instead, because they move with the code.
    In CMake files, a command is ignored as a whole, and an `if()` together with its `else()` and `endif()`.
  - To ignore code from inside the file, put it between `// beman-tidy off` and `// beman-tidy on`, or between `/* beman-tidy off */` and `/* beman-tidy on */` to ignore only a part of a line. Without the second one, the rest of the file is ignored.
    They are written and work like the [`clang-format` ones](https://clang.llvm.org/docs/ClangFormatStyleOptions.html#disabling-formatting-on-a-piece-of-code), so a line comment can also give a reason (e.g., `// beman-tidy off: generated code`).
    In CMake files, use `# beman-tidy off` and `# beman-tidy on`.

- Example:
  ```yaml
  ignored_paths:
    # Ignores a single file
    - include/beman/optional/detail/stl_interfaces/config.hpp

    # Ignores a directory and everything inside it
    - include/beman/optional/another_dir

    # Ignores every generated header, wherever it is
    - "**/generated/*.hpp"

    # Checks one file anyway, even though the pattern above covers it
    - "!include/beman/optional/generated/api.hpp"

    # Ignores a directory only for the copyright check
    - include/beman/optional/detail/stl_interfaces/: [file.copyright]

    # Ignores two lines of a file
    - include/beman/optional/optional.hpp:139-140

    # Ignores a file only for one rule, except for ten of its lines
    - include/beman/optional/config.hpp: [cpp.no_flag_forking]
    - "!include/beman/optional/config.hpp:20-29": [cpp.no_flag_forking]
  ```

- `use_gitignore` - Whether the `.gitignore` files of the repository are honored. Defaults to `true`.
  - Every `.gitignore` in the repository is applied, each relative to its own directory, exactly as git applies them. A `.gitignore` inside an ignored directory is not read.
  - `README.md` and `LICENSE` are mandatory and are checked even if a `.gitignore` matches them. A warning is printed when that happens.
  - As in git, a path below an ignored *directory* cannot be re-included: if a `.gitignore` has `generated/`, no `!generated/api.hpp` entry brings `api.hpp` back. The repository has to ignore `generated/*` instead.
  - Set it to `false` to check paths that the repository does not track:

  ```yaml
  use_gitignore: false
  ```

- Ignore sources are consulted in this order, and the first pattern that matches decides:
  1. `ignored_paths` from `.beman-tidy.yaml`, then the default list
  2. the `.gitignore` files of the repository, deepest directory first
  3. beman-tidy's built-in ignores (`build/`, `.git/`, `__pycache__/`, IDE directories, ...)

- `disabled_rules` - A list of rule names (or patterns) to be completely skipped during checks.
  - Entries use [`.gitignore` pattern syntax](https://git-scm.com/docs/gitignore#_pattern_format), matched against rule names: wildcards (`*`, `?`, `[abc]`) and a leading `!` to re-enable a rule.
  - To disable a specific rule, provide its exact name (e.g., `readme.title`).
  - To disable all rules in a category, use a glob pattern with `*` (e.g., `readme.*` to skip all readme checks).
  - To disable a specific rule across all categories, use `*.rule_name` (e.g., `*.title`).
  - To disable a rule only for some paths, map it to a list of `ignored_paths` patterns.
  - Unknown patterns that don't match any known rule will produce a warning and be skipped.
  - Disabled rules appear as "disabled" in the summary and are excluded from coverage calculations.

- Example:
  ```yaml
  disabled_rules:
    # Disable a single rule
    - readme.title

    # Disable all readme checks
    - readme.*

    # Checks the badges though, overriding the row above
    - "!readme.badges"

    # Disable all rules named "title" across categories
    - "*.title"

    # Disable all cmake checks only for the examples
    - cmake.*: [examples/]
  ```

## Fix-inplace Status

- The CLI exposes `--fix-inplace`, but auto-fix support is currently limited.

## Troubleshooting / FAQ

- Why is a check reported as skipped?
  - Some checks are intentionally skippable/dummy implementations and emit a reason in verbose mode.
- Why do I see "not implemented" in the summary?
  - The check exists in the Beman Standard snapshot but does not yet have an implemented checker.
- How do I ignore files/directories?
  - Use `ignored_paths` in `.beman-tidy.yaml`. Entries use `.gitignore` pattern syntax.
- Why is a file in my repository not being checked at all?
  - It is probably matched by your `.gitignore`, which beman-tidy honors by default. Set `use_gitignore: false` in `.beman-tidy.yaml` to check ignored files too, or re-include a single path with a `!` entry in `ignored_paths`.
- How do I disable specific rules?
  - Use `disabled_rules` in `.beman-tidy.yaml`. You can specify exact rule names or glob patterns like `readme.*`.
- How do I get more detail?
  - Run with `--verbose` to print per-check diagnostics.

## Integrating beman-tidy into Your Library

Please refer to the [How to Integrate beman-tidy pre-commit Hook in Your Library](docs/pre-commit.md) for more details.

## Contributing on beman-tidy

Please refer to the [Beman Tidy Development Guide](docs/dev-guide.md) for more details.

## License

Licensed under Apache-2.0 WITH LLVM-exception. See `LICENSE`.
