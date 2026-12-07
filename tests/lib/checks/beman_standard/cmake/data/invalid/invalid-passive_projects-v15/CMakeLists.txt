# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

cmake_minimum_required(VERSION 3.30...4.3)

project(beman.exemplar LANGUAGES CXX)

# Variable names are case-sensitive: this guards a different variable.
if(NOT DEFINED cmake_cxx_standard)
    set(CMAKE_CXX_STANDARD 23)
endif()

add_library(beman.exemplar INTERFACE)
