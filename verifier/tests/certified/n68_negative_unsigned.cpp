#include <cstddef>
#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A negative literal meeting an unsigned value is converted to a huge unsigned value.
void root(unsigned u) {
    topstack::GrowBuf<unsigned> b;
    if (!b.push(u)) return;
    unsigned v = u + -1;
    b[0] = v;
}
