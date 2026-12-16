#include <cstddef>
#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// Casts to char are not in the subset: a char of the certified code is always 0..126.
void root(int x) {
    topstack::GrowBuf<char> b;
    if (!b.push(static_cast<char>(x))) return;
}
