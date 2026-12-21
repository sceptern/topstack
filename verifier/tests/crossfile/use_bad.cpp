#include <cstdio>
#include "h.hpp"
void run(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < 10; ++i) if (!b.push(i)) return;
    if (n < 0 || n >= b.size()) return;
    reset(b);
    int r = b[n];
    std::printf("%d\n", r);
}
