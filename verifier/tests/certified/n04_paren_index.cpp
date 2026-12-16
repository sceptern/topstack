#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
void bad(int i) {
    topstack::GrowBuf<int> b;
    if (!b.push(1)) return;
    if (i < b.size()) {
        b[(i)] = 7;
    }
}
