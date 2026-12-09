# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

include(FetchContent)

FetchContent_Declare(
    wg21
    GIT_REPOSITORY https://github.com/mpark/wg21.git
    EXCLUDE_FROM_ALL
)
FetchContent_MakeAvailable(wg21)
