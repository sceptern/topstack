#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// A 32-bit value shifted by 32.
void shifts(int n) {
    topstack::GrowBuf<unsigned> b;
    unsigned m = 1u << 32;
    if (!b.push(m + static_cast<unsigned>(n))) return;
}
