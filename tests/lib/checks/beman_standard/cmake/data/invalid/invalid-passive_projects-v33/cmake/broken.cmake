# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

if(BEMAN_EXEMPLAR_SOMETHING)
    string(REPLACE "-Werror" ""
        "CMAKE_CXX_FLAGS" "${CMAKE_CXX_FLAGS}")
