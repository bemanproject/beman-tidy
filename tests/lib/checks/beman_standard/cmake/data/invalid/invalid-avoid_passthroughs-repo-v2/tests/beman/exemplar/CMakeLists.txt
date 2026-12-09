# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

add_executable(beman.exemplar.tests.identity identity.test.cpp)
target_link_libraries(beman.exemplar.tests.identity PRIVATE beman::exemplar)
