#include <topstack/grow_buf.hpp>
#include <iostream>
// The chosen operand of ?: is checked like any other read: i < 10 does not guard b[i].
void run(int n, int i) {
    topstack::GrowBuf<int> b;
    for (int k = 0; k < n; k++) {
        if (!b.push(k)) return;
    }
    int v = i >= 0 && i < 10 ? b[i] : 0;
    std::cout << v << "\n";
}
