// V48 (refused): an overloaded function template with a default argument.
#include <cstdio>
#include <topstack/grow_buf.hpp>
template <class T> static T pick(T a, T b) {
    if (a > b) return a;
    return b;
}
template <class T> static T pick(T a, T b, T c, T d = 0) {
    T m = pick(a, b);
    T k = pick(c, d);
    return pick(m, k);
}
void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    int s = pick(n, 9, 4);
    std::printf("%d\n", s);
}
