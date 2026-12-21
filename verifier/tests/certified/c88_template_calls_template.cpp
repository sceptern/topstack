// V39: a function template calling another function template. C++ deduces the inner call's
// arguments from the outer template's (F, or T); the instance a call names is the one for
// the outer instance's arguments, a lambda's captures passed along.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

template <class F>
static int apply_one(F& f, int x) { return f(x); }

template <class F>
static int apply_all(topstack::GrowBuf<int>& b, F& f) {
    int t = 0;
    for (int x : b) t = t + apply_one(f, x);
    return t;
}

template <class T>
static T twice(T v) { return v + v; }

template <class T>
static T quad(T v) {
    T a = twice(v);
    return twice(a);
}

void run(int n) {
    topstack::Scope s;
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; ++i) if (!b.push(i)) return;
    int k = 3;
    auto f = [k](int x) { return x * k; };
    int t = apply_all(b, f);
    int q = quad(n);
    long long y = quad(static_cast<long long>(n) * 1000000000LL);
    std::printf("%d %d %lld\n", t, q, y);
}
