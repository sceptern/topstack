// V48: two overloads of a function template, told apart by parameter count.
#include <cstdio>
#include <topstack/grow_buf.hpp>
template <class T> static T pick(T a, T b) {
    if (a > b) return a;
    return b;
}
template <class T> static T pick(T a, T b, T c) {
    T m = pick(a, b);
    return pick(m, c);
}
void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    int r = pick(n, 3);
    int s = pick(n, 9, 4);
    long long t = pick(static_cast<long long>(n), 7LL, 2LL);
    std::printf("%d %d %lld\n", r, s, t);
}
