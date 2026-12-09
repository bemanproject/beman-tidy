# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

target_sources(
    beman.exemplar
    PUBLIC FILE_SET HEADERS BASE_DIRS ${PROJECT_SOURCE_DIR}/include FILES ${BEMAN_EXEMPLAR_HEADERS}
)
