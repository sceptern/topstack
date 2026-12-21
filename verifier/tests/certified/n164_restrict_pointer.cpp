#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V31: `__restrict` is allowed only on buffer and pool references, not on pointers.

static void first(topstack::GrowBuf<int>& b, int* __restrict p) { if (0 < b.size()) b[0] = *p; }

void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    int* p = &b[0];
    first(b, p);
}
