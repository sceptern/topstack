// V42: a mutable lambda held by a struct template, Ticker<decltype(f)> a{f}: each object holds
// its own copy of the lambda's state, which its calls change; f keeps its own.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

namespace {
template <class F> struct Ticker {
    F next;
    long long sum = 0;
    int calls = 0;
    void feed(int x) {
        int v = next(x);
        sum = sum + v;
        calls = calls + 1;
    }
};
}

void run(int n) {
    topstack::Scope s;
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; ++i) if (!b.push(i)) return;
    int base = n;
    auto f = [base](int x) mutable -> int { base = base + x; return base; };
    int first = f(1);
    Ticker<decltype(f)> a{f};
    Ticker<decltype(f)> c{f};
    for (int i = 0; i < n; ++i) {
        a.feed(i);
    }
    c.feed(5);
    int again = f(2);
    long long x = a.sum;
    int k = a.calls;
    long long y = c.sum;
    std::printf("%d %lld %d %lld %d\n", first, x, k, y, again);
}
