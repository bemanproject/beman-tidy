# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

# Opt-in dependency provider (CMAKE_PROJECT_TOP_LEVEL_INCLUDES): it backs
# find_package() calls, so the root cmake/ directory is not scanned.
include(FetchContent)

FetchContent_Declare(
    googletest
    GIT_REPOSITORY https://github.com/google/googletest.git
)
