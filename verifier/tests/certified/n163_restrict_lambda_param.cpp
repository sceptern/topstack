#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V31: `__restrict` is allowed only on function and method parameters, not a lambda's.

void run(int n) {
    topstack::GrowBuf<int> a;
    if (!a.push(n)) return;
    auto f = [&](topstack::GrowBuf<int>& __restrict b) { if (0 < b.size()) b[0] = b[0] + 1; };
    f(a);
}
