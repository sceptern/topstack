// V41: a lambda as a struct template's argument, Counter<decltype(f)> c{f}: the object holds
// the lambda's copies, and the methods call it.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

namespace {
template <class F> struct Counter {
    F step;
    long long sum = 0;
    int hits = 0;
    void feed(int x) {
        long long v = step(x) + 1;
        sum = sum + v;
        if (step(x) > 10) hits = hits + 1;
    }
};
}

void run(int n) {
    topstack::Scope s;
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; ++i) if (!b.push(i)) return;
    int lo = n;
    long long scale = 3;
    auto f = [lo, scale](int x) -> long long { return (x + lo) * scale; };
    auto g = [lo](int x) { return x - lo; };
    Counter<decltype(f)> a{f};
    Counter<decltype(f)> c{f};
    Counter<decltype(g)> d{g};
    for (int i = 0; i < n; ++i) {
        int v = i;
        a.feed(v);
        d.feed(v);
    }
    c.feed(100);
    long long x = a.sum;
    int h = a.hits;
    long long y = c.sum;
    long long z = d.sum;
    std::printf("%lld %d %lld %lld\n", x, h, y, z);
}
