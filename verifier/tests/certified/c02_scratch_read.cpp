#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
#include <topstack/scratch.hpp>
void run(int n) {
    topstack::Scratch t;
    topstack::GrowBuf<int> b;
    int x = 0;
    if (!(std::cin >> x)) return;
    for (int k = 0; k < 8; ++k) {
        if (!b.push(x)) return;
    }
    if (n >= 0 && n < b.size()) {
        int* p = &b[n];
        *p = x;
    } else {
        b.clear();
    }
}
