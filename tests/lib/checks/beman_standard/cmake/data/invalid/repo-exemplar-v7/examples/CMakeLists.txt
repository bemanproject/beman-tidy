# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

include(ExternalProject)

externalproject_add(
    fmt
    URL https://github.com/fmtlib/fmt/archive/refs/tags/11.0.2.tar.gz
)

add_executable(beman.exemplar.examples.identity_direct_usage)
