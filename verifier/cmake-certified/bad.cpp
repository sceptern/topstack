#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// Missing upper bound: n can equal b.size().
void off_by_one(int n) {
    topstack::GrowBuf<int> b;
    for (int k = 0; k < 4; k++) {
        if (!b.push(k)) return;
    }
    if (n >= 0) {
        b[n] = 1;
    }
}
