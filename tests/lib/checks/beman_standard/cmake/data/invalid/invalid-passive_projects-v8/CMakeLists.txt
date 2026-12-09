# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

cmake_minimum_required(VERSION 3.30...4.3)

project(beman.exemplar LANGUAGES CXX)

set(CMAKE_CXX_FLAGS_RELEASE "-O3")

add_library(beman.exemplar INTERFACE)
