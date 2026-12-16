#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
void process(int n, int i) {
    topstack::GrowBuf<int> b;
    for (int k = 0; k < n; k++) {
        if (!b.push(k)) return;
    }
    if (i < b.size()) {
        b[i] = 7;
    }
    topstack::Scope s;
    int* p = topstack::make<int>(3);
    if (!p) return;
    *p = 4;
}
