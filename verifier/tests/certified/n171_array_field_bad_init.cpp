#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V34: an array field's values are literals of its type, not expressions of its type.
struct Board {
    double ratios[2] = {0.5, 1.0 / 3.0};
};

void run(int n) {
    topstack::GrowBuf<int> log;
    Board b;
    if (!log.push(n)) return;
}
