// V24: lambdas passed to function templates. Each call names the template's instance for
// that lambda; the instance takes the lambda's captures in place of its parameter, and a
// call of the parameter is a call of the lambda. A mutable lambda is passed by reference.
#include <topstack/grow_buf.hpp>

template <class F>
static int apply_twice(F f, int x) {
    int a = f(x);
    return f(a);
}

template <class F>
static bool fill(topstack::GrowBuf<int>& b, int n, F& step) {
    for (int i = 0; i < n; i++) {
        int v = step(i);
        if (!b.push(v)) return false;
    }
    return true;
}

template <class F>
static void each(topstack::GrowBuf<int>& b, F f) {
    for (int v : b) {
        f(v);
    }
}

void lambdas_demo(int n, int k) {
    topstack::GrowBuf<int> b;
    auto add = [&](int v) { return v + k; };
    int r = apply_twice(add, 3);
    int total = 0;
    auto acc = [&total](int v) mutable -> int { total = total + v; return total; };
    if (!fill(b, n, acc)) return;
    int big = 0;
    auto count = [&big](int v) { if (v > 10) big = big + 1; };
    each(b, count);
    if (r >= 0 && r < b.size()) {
        b[r] = total + big;
    }
}
