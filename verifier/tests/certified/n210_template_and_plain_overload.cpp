// V48 (refused): a function template and a plain function with the same name.
#include <cstdio>
#include <topstack/grow_buf.hpp>
template <class T> static T pick(T a, T b) {
    if (a > b) return a;
    return b;
}
static int pick(int a, int b, int c) {
    int m = pick(a, b);
    return pick(m, c);
}
void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    int s = pick(n, 9, 4);
    std::printf("%d\n", s);
}
