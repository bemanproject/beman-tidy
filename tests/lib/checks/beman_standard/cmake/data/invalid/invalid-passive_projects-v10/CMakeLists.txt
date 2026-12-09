# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

cmake_minimum_required(VERSION 3.30...4.3)

project(beman.exemplar LANGUAGES CXX)

function(beman_exemplar_setup)
    set(CMAKE_CXX_STANDARD 20 PARENT_SCOPE)
endfunction()

beman_exemplar_setup()

add_library(beman.exemplar INTERFACE)
