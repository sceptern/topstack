// V24: a mutable lambda passed by value: twice works on its own copy of n, which the
// instance cannot share with the caller's lambda. Rejected (take F& instead).
#include <topstack/grow_buf.hpp>

template <class F>
static int twice(F f) {
    int a = f(1);
    return f(a);
}

void copy_demo(int k) {
    topstack::GrowBuf<int> b;
    if (!b.push(1)) return;
    int n = k;
    auto cnt = [n](int v) mutable -> int { n = n + v; return n; };
    int r = twice(cnt);
    if (r >= 0 && r < b.size()) b[r] = 1;
}
