#include <cstddef>
#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// An int argument for an unsigned parameter: a negative value would change.
unsigned twice(unsigned x) {
    return x * 2u;
}

void root(int v) {
    topstack::GrowBuf<unsigned> b;
    if (!b.push(twice(v))) return;
}
