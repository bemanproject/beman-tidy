# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

# Non-UTF-8 byte on purpose: café
add_executable(beman.exemplar.examples.identity identity.cpp)
target_link_libraries(beman.exemplar.examples.identity PRIVATE beman::exemplar)
