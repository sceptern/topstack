#pragma once
#ifdef __clang__
inline int width() { return 4; }
#else
inline int width() { return 400000000; }
#endif
