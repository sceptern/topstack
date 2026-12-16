// V24: rd reads k (captured by reference, never written by rd), so each call of rd is
// passed k's value then; bump_then also takes k by reference and changes it before calling
// rd, which would read the old value. Rejected.
#include <topstack/grow_buf.hpp>

template <class F>
static int bump_then(F f, int& k) {
    k = k + 5;
    return f(0);
}

void stale_demo(int k) {
    topstack::GrowBuf<int> b;
    if (!b.push(1)) return;
    auto rd = [&](int v) -> int { return v + k; };
    int r = 0;
    r = bump_then(rd, k);
    if (r >= 0 && r < b.size()) b[r] = 1;
}
