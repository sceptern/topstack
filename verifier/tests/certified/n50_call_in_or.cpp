#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// A call on the right of || runs only sometimes; it cannot be hoisted.
int sq(int x) {
    return x * x;
}

void maybe(int n) {
    topstack::GrowBuf<int> b;
    if (n > 3 || sq(n) > 4) {
        if (!b.push(n)) return;
    }
}
