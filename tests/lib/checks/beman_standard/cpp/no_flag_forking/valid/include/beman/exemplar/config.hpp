// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
#ifndef BEMAN_EXEMPLAR_CONFIG_HPP
#define BEMAN_EXEMPLAR_CONFIG_HPP

// The Beman Standard's config.hpp: a flag-independent default for users who vendor include/.
#if !defined(__has_include) || __has_include(<beman/exemplar/config_generated.hpp>)
    #include <beman/exemplar/config_generated.hpp>
#else
    #define BEMAN_EXEMPLAR_USE_DEDUCING_THIS() 1
#endif

#endif
