#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V34: a struct with an array field is not an element of TopStack memory.
struct Cell {
    int v[2] = {};
};

void run(int n) {
    topstack::GrowBuf<Cell> cells;
    topstack::GrowBuf<int> log;
    if (!log.push(n)) return;
}
