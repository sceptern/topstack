#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
void bad(int n) {
    topstack::GrowBuf<int> b;
    for (int k = 0; k < 4; k++) {
        if (!b.push(k)) return;
    }
    int* p = &b[3];
    b.truncate(1);
    *p = 9;
}
