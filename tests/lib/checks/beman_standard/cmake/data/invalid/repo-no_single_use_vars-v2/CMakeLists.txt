# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

cmake_minimum_required(VERSION 3.30...4.3)

project(
    beman.exemplar
    DESCRIPTION "A Beman Library Exemplar"
    LANGUAGES CXX
    VERSION 0.1.0
)

add_library(beman.exemplar INTERFACE)
add_library(beman::exemplar ALIAS beman.exemplar)

# Used once here; the second use is in an ignored path (extras/).
set(BEMAN_EXEMPLAR_HEADERS include/beman/exemplar/identity.hpp)
install(FILES ${BEMAN_EXEMPLAR_HEADERS} DESTINATION include/beman/exemplar)
