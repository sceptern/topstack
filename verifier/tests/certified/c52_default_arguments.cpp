#include <topstack/grow_buf.hpp>
#include <iostream>
// V25: default arguments (literals) on certified functions.
static int scaled(int x, int factor = 3, int offset = -1) { return x * factor + offset; }
static bool fill(topstack::GrowBuf<int>& b, int n, int start = 0) {
    for (int k = 0; k < n; k++) {
        if (!b.push(start + k)) return false;
    }
    return true;
}
void run(int n, int i) {
    topstack::GrowBuf<int> b;
    if (!fill(b, n)) return;
    if (!fill(b, 2, 10)) return;
    int a = scaled(n);
    int c = scaled(n, 2);
    int d = scaled(n, 2, 5);
    if (i >= 0 && i < b.size()) {
        b[i] = scaled(b[i]);
    }
    std::cout << a << " " << c << " " << d << "\n";
}
