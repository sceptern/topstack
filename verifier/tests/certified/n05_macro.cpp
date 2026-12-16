#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
#define LIMIT 4
void bad(int n) {
    topstack::GrowBuf<int> b;
    for (int k = 0; k < LIMIT; k++) {
        if (!b.push(k)) return;
    }
}
