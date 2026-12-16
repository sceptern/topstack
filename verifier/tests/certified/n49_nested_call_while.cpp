#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// A call inside an expression must terminate: no while loops in the callee.
int spin(int x) {
    int r = x;
    while (r > 0) {
        r = r - 1;
    }
    return r;
}

void looping(int n) {
    topstack::GrowBuf<int> b;
    int y = spin(n) + 1;
    if (!b.push(y)) return;
}
