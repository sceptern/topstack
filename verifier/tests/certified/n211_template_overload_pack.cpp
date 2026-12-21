// V48 (refused): an overloaded function template with a parameter pack.
#include <cstdio>
#include <topstack/grow_buf.hpp>
template <class T> static T pick(T a, T b) {
    if (a > b) return a;
    return b;
}
template <class T, class... R> static T pick(T a, T b, R... rest) {
    return pick(a, b);
}
void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    int s = pick(n, 9, 4);
    std::printf("%d\n", s);
}
