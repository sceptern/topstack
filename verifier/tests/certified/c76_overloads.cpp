#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V35: overloaded helpers, picked by argument count and by argument type.
static int area(int w) { return w * w; }
static int area(int w, int h) { return w * h; }
static long long area(long long w) { return w * 2; }

void run(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; ++i) {
        if (!b.push(area(i) + area(i, 3))) return;
    }
    long long big = n;
    long long s = area(big);
    int t = 0;
    int k = 2;
    if (k < b.size()) t = b[k];
    std::cout << t << " " << s << "\n";
}
