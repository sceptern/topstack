#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// A shift by a count that may be 32 or more (undefined in C++).
void shifts(int n) {
    topstack::GrowBuf<unsigned> b;
    unsigned m = 1u << n;
    if (!b.push(m)) return;
}
