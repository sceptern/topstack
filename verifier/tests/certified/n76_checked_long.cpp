#include <cstddef>
#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// Checked arithmetic is for int results only.
void root(long long a, long long c) {
    topstack::GrowBuf<long long> b;
    long long x = 0;
    if (__builtin_add_overflow(a, c, &x)) return;
    if (!b.push(x)) return;
}
