# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

include(ExternalProject)

# Builds an in-tree helper; nothing is downloaded.
ExternalProject_Add(
    exemplar_codegen
    SOURCE_DIR ${CMAKE_CURRENT_SOURCE_DIR}/tools/codegen
    DOWNLOAD_COMMAND ""
    INSTALL_COMMAND ""
)
