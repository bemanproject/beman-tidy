# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

# Missing endif(): cannot be parsed, so it is checked line by line.
if(BEMAN_EXEMPLAR_SOMETHING)
    string(APPEND CMAKE_CXX_FLAGS " -Wall")
