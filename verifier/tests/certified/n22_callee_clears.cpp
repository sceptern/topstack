#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
bool wipe(topstack::GrowBuf<int>& b) {
    b.clear();
    return true;
}
void bad(int i) {
    topstack::GrowBuf<int> b;
    for (int k = 0; k < 4; k++) {
        if (!b.push(k)) return;
    }
    if (i >= 0 && i < b.size()) {
        if (!wipe(b)) return;
        b[i] = 7;
    }
}
