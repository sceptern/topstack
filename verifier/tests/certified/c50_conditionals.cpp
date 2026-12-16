#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
// V25: c ? a : b. Only the chosen operand runs, so a guarded index is safe.
static int pick(int a, int b) { return a < b ? b : a; }
static long long widen(int x) { return x >= 0 ? static_cast<long long>(x) : -1ll; }
void run(int n, int i, int j) {
    topstack::GrowBuf<int> b;
    for (int k = 0; k < n; k++) {
        if (!b.push(k % 2 == 0 ? k : -k)) return;
    }
    int v = i < b.size() ? b[i] : 0;
    int w = 1 + (j >= 0 && j < b.size() ? b[j] : (v > 3 ? v : 3));
    if (i < b.size()) {
        b[i] = (w > v ? w : v);
    }
    int m = pick(v, w > 0 ? w : -w);
    long long z = widen(m);
    bool big = z > 10 ? true : false;
    if (big ? v > 0 : w > 0) {
        std::cout << v << " " << w << "\n";
    }
    std::cout << m << " " << z << "\n";
}
