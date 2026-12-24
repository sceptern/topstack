#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// V76 (was n55): ordinary code may throw, which ends the certified run from any function.
static void show(topstack::GrowBuf<int>& b, int i) {
    if (i >= 0 && i < b.size()) {
        int v = b[i];
        std::cout << v << "\n";
    }
}

void shower(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    show(b, 0);
}
