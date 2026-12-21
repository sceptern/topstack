// V39 (refused): a mutable lambda passed on to a template that takes it by value would be copied, with its own state.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

template <class F>
static int apply_one(F f, int x) { return f(x); }

template <class F>
static int apply_all(topstack::GrowBuf<int>& b, F& f) {
    int t = 0;
    for (int x : b) t = t + apply_one(f, x);
    return t;
}

void run(int n) {
    topstack::Scope s;
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; ++i) if (!b.push(i)) return;
    int k = 3;
    int c = 0;
    auto f = [k, &c](int x) mutable { c = c + 1; return x * k; };
    int t = apply_all(b, f);
    std::printf("%d\n", t);
}
