// V48 (refused): two overloads of a function template with the same number of
// parameters, so a call's argument count can't say which one clang picked.
#include <cstdio>
#include <topstack/grow_buf.hpp>
template <class T> static T pick(T a, T b) {
    if (a > b) return a;
    return b;
}
template <class T> static T pick(T a, T* b) {
    if (a > *b) return a;
    return *b;
}
void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    int r = pick(n, 3);
    std::printf("%d\n", r);
}
