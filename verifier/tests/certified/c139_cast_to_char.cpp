#include <cstddef>
#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V69: a cast to char (the direct proof covers it; a char is signed, -128 to 127).
void root(int x) {
    topstack::GrowBuf<char> b;
    if (!b.push(static_cast<char>(x))) return;
}
