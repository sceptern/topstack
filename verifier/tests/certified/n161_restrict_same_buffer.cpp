#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V31: one buffer passed to two `__restrict` parameters is refused.

static void add2(topstack::GrowBuf<int>& __restrict a, topstack::GrowBuf<int>& __restrict b) {
    int m = static_cast<int>(a.size());
    if (static_cast<int>(b.size()) < m) m = static_cast<int>(b.size());
    for (int i = 0; i < m; i++) a[i] = a[i] + b[i];
}

void run(int n) { topstack::GrowBuf<int> a; for (int i = 0; i < 8; i++) { if (!a.push(i + n)) return; } add2(a, a); }
