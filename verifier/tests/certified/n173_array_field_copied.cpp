#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V34: a struct with an array field is not copied by value.
struct Pair {
    int v[2] = {};
};

static int first(Pair p) {
    return p.v[0];
}

void run(int n) {
    topstack::GrowBuf<int> log;
    Pair p;
    int f = first(p);
    if (!log.push(f + n)) return;
}
