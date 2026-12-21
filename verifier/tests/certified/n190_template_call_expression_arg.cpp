// V39 (refused): inside a template, twice(v + 1) deduces T from an expression, outside the one form the comparison checks.
#include <cstdio>
#include <topstack/grow_buf.hpp>

template <class T>
static T twice(T v) { return v + v; }

template <class T>
static T quad(T v) {
    T a = twice(v + 1);
    return twice(a);
}

void run(int n) {
    topstack::GrowBuf<long long> b;
    int x = quad(n);
    long long y = quad(static_cast<long long>(n) * 1000000000LL);
    if (!b.push(y)) return;
    long long z = b[0];
    std::printf("%d %lld\n", x, z);
}
