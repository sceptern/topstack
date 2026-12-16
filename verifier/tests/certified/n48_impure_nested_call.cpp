#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// A call inside an expression must be to a pure function (by-value parameters).
bool bump(topstack::GrowBuf<int>& b, int v) {
    if (!b.push(v)) return false;
    return true;
}

int count(topstack::GrowBuf<int>& b) {
    int c = 0;
    for (int i = 0; i < 3; i++) {
        if (i < b.size()) {
            c = c + 1;
        }
    }
    return c;
}

void impure(int n) {
    topstack::GrowBuf<int> b;
    if (!bump(b, n)) return;
    int y = count(b) + 1;
}
