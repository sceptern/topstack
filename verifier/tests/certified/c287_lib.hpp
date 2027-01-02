#ifndef _C287_LIB_H_
#define _C287_LIB_H_
#include <string>
#include <cstddef>
#if defined(_WIN32)
#  define C287_API __declspec(dllexport)
#elif defined(__GNUC__) && __GNUC__ >= 4
#  define C287_API __attribute__((visibility("default")))
#else
#  define C287_API
#endif
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused"
#define C287_LIMIT(a, b) \
    ((a) < (b) ? (a) : (b))
#if __cplusplus >= 201703L
inline std::size_t smaller(std::size_t a, std::size_t b) { return C287_LIMIT(a, b); }
#endif
class C287_API Names { public: std::string first; int count = 0; };
#pragma GCC diagnostic pop
#undef C287_LIMIT
#endif
