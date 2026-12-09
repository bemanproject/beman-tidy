// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

#if defined(BEMAN_EXEMPLAR_USE_RANGES) /* the fallback below
                                         is still flag-dependent */ \
    || defined(__cpp_lib_ranges)
void use_ranges();
#endif
