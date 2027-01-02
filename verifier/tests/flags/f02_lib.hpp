#ifndef F02_LIB_HPP
#define F02_LIB_HPP
#if defined(F02_IMPL)
#  define F02_API __attribute__((visibility("default")))
#else
#  define F02_API
#endif
#ifndef F02_LEVEL
#  define F02_LEVEL 1
#endif
struct Counts {
#if F02_LEVEL > 1
    long long wide;
#endif
    int small;
};
#ifdef F02_SPLIT
#  ifdef __clang__
inline int which() { return 1; }
#  else
inline int which() { return 2; }
#  endif
#endif
F02_API int elsewhere(int n);
#endif
