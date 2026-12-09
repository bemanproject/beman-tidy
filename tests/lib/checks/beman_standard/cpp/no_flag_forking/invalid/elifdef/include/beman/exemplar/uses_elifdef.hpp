// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

#if defined(BEMAN_EXEMPLAR_USE_CONCEPTS)
void use_concepts();
#elifdef __cpp_lib_ranges
void use_ranges();
#endif
