#include <cstddef>
#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// bool is not a number in the subset: no arithmetic on it.
void root(bool f) {
    topstack::GrowBuf<int> b;
    if (!b.push(f + 1)) return;
}
