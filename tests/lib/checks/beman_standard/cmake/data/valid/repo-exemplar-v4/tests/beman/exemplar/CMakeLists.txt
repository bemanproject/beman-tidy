# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

# Previously fetched with:
# FetchContent_Declare(
#     GTest
#     GIT_REPOSITORY https://github.com/google/googletest.git
# )
find_package(GTest REQUIRED)

add_executable(beman.exemplar.tests.identity)
