# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

# Nested CMake files are checked too, not only the top-level CMakeLists.txt.
add_executable(beman.exemplar.tests)
target_compile_definitions(beman.exemplar.tests INTERFACE BEMAN_EXEMPLAR_TESTING=1)
