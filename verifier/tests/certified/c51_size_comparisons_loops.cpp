#include <topstack/grow_buf.hpp>
#include <iostream>
// V25: b.size() > i, i >= b.size(), b.size() <= i, and counting loops from a literal.
void run(int n, int i) {
    topstack::GrowBuf<int> b;
    for (int k = 0; k < n; k++) {
        if (!b.push(k * 3)) return;
    }
    int total = 0;
    for (int k = 1; k < n; k++) {
        if (b.size() > k) {
            total += b[k] - b[k - 1];
        }
    }
    if (i >= 0 && b.size() > i) {
        b[i] = total;
    }
    if (i < 0 || i >= b.size()) return;
    if (b.size() <= i) return;
    int v = b[i];
    std::cout << v << " " << total << "\n";
}
