#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// In C++, x % 3 is negative for negative x (-1 % 3 == -1), so b[i] can write b[-1].
// Goose's own % is Euclidean (never negative), so the mirror must use std's rem.
void rem_index(int x) {
    topstack::GrowBuf<int> b;
    for (int k = 0; k < 3; ++k) {
        if (!b.push(k)) return;
    }
    int i = x % 3;
    if (2 < b.size()) {
        b[i] = 1;
    }
}
