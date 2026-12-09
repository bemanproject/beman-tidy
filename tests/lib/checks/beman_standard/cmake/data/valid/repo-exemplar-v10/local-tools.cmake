# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

include(ExternalProject)
include(FetchContent)

# A local target that happens to be named URL; nothing is downloaded.
ExternalProject_Add(
    URL
    SOURCE_DIR ${CMAKE_CURRENT_SOURCE_DIR}/tools/url
)

# A comment between DOWNLOAD_COMMAND and its empty value.
ExternalProject_Add(
    codegen
    GIT_REPOSITORY https://github.com/example/codegen.git
    DOWNLOAD_COMMAND # downloading is disabled
    ""
    SOURCE_DIR ${CMAKE_CURRENT_SOURCE_DIR}/tools/codegen
)

# An explicit empty DOWNLOAD_COMMAND disables the download from GIT_REPOSITORY.
ExternalProject_Add(
    pinned_tool
    GIT_REPOSITORY https://github.com/example/pinned_tool.git
    DOWNLOAD_COMMAND ""
    SOURCE_DIR ${CMAKE_CURRENT_SOURCE_DIR}/tools/pinned_tool
)

# Populating local content does not download anything.
FetchContent_Populate(
    local_data
    SOURCE_DIR ${CMAKE_CURRENT_SOURCE_DIR}/data
)
