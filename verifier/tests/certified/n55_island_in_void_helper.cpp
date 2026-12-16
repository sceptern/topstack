#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// Ordinary code may throw, so it is allowed only where a failure can be reported:
// roots and bool helpers, not void or value functions.
void show(topstack::GrowBuf<int>& b, int i) {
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
