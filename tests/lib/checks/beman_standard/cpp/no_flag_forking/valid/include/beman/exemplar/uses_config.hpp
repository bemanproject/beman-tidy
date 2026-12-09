// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

#ifndef USES_CONFIG_HPP
#define USES_CONFIG_HPP

#include <beman/my_lib/config.hpp>

#if BEMAN_MY_LIB_USE_DEDUCING_THIS
void use_deducing_this();
#endif

// Do not flag __cpp_* mentions in comments, e.g. __cpp_explicit_this_parameter
/*
#if __cpp_concepts
#endif
*/

#if BEMAN_MY_LIB_USE_RANGES // replaces __cpp_lib_ranges
void use_ranges();
#endif

#if BEMAN_MY_LIB_USE_FORMAT /* replaces __cpp_lib_format */
void use_format();
#endif

// Identifiers that merely contain __cpp_ are not feature test macros.
#if 202207 <= disabled__cpp_lib_forward_like
void use_forward_like();
#endif

#if __cplusplus >= 202002L
void use_cpp20();
#endif

inline constexpr const char* ftm_name = "__cpp_concepts";

#if BEMAN_MY_LIB_USE_CONCEPTS /* replaces __cpp_concepts,
                                 see config.hpp */
void use_concepts();
#endif

// Other predefined macros and operators that merely contain "cpp" are fine.
#if defined(__has_cpp_attribute) && __has_cpp_attribute(nodiscard)
void use_nodiscard();
#endif

#if BEMAN_MY_LIB_USE_CONCEPTS /* formerly __cpp_concepts
*/
void use_concepts_again();
#endif

// Directive-looking text inside a multi-line raw string literal is not a directive.
inline constexpr const char* generated_header = R"cpp(
#if __cpp_concepts
#endif
)cpp";

inline constexpr const char* prefixed_raw = u8R"x(
    #ifdef __cpp_lib_ranges
)x";

// A block comment whose opening delimiter is split by a line splice still hides its contents.
/\
*
#if __cpp_concepts
#endif
*/

// Digit separators and character literals do not start a literal that hides the next directive.
inline constexpr int million = 1'000'000;
inline constexpr char quote = '"';
#if BEMAN_MY_LIB_USE_FORMAT
void use_format_again();
#endif

#endif
