#include <cstdio>
#include "g.hpp"
void run(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; ++i) if (!grow(b)) return;
    int p = pick(b, n - 1);
    std::printf("%d\n", p);
}
