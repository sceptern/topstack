#include <cstddef>
#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// int and unsigned meet in a comparison: C++ converts the int to unsigned, so -1 < 1u is
// false. Goose refuses the mix too; V11 requires a cast.
void root(int i, unsigned u) {
    topstack::GrowBuf<int> b;
    if (!b.push(1)) return;
    if (i < u) {
        b[0] = 2;
    }
}
