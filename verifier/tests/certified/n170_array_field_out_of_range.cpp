#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V34: an index into an array field must be proved in range against its length.
struct Board {
    int cells[9] = {};
};

static int at(Board& b, int i) {
    int v = 0;
    if (i >= 0 && i < 10) v = b.cells[i];
    return v;
}

void run(int n) {
    topstack::GrowBuf<int> log;
    Board b;
    int v = at(b, n);
    if (!log.push(v)) return;
}
