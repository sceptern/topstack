#include <cstdio>
#include "g.hpp"
static int one() { return 2; }
void run(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; ++i) if (!grow(b)) return;
    int p = pick(b, n - 1);
    int o = one();
    std::printf("%d %d\n", p, o);
}
