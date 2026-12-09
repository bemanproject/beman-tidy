# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

if(BEMAN_EXEMPLAR_SOMETHING)
# Reading the user's flags into another variable keeps them unchanged.
string(REPLACE "-Werror" "" BEMAN_EXEMPLAR_FLAGS "${CMAKE_CXX_FLAGS}")
string(REGEX MATCH "-O[0-9]" BEMAN_EXEMPLAR_OPT "${CMAKE_CXX_FLAGS_RELEASE}")
list(TRANSFORM CMAKE_CXX_FLAGS PREPEND "-I" OUTPUT_VARIABLE BEMAN_EXEMPLAR_LIST)
set(CMAKE_CXX_FLAGS "-Wall" CACHE STRING "Default flags")
