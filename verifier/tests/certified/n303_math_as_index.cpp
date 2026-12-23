// V70: nothing is known of what a math function gives.
#include <cmath>
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
void root() {
    topstack::Scope sc;
    topstack::GrowBuf<int> b;
    if (!b.push(1)) return;
    double x = std::sqrt(4.0);
    if (x >= 0.0 && x < 100.0) {
        int i = static_cast<int>(x);
        int v = b[i];
        std::printf("%d\n", v);
    }
}
