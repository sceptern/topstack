#include <cstddef>
#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A long long value narrowed to int without a cast.
void root(long long big) {
    topstack::GrowBuf<int> b;
    if (!b.push(1)) return;
    int x = big;
    b[0] = x;
}
