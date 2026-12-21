#include "g.hpp"
static int one() { return 1; }
bool grow(topstack::GrowBuf<int>& b) {
    int v = one();
    if (!b.push(v)) return false;
    return true;
}
int pick(topstack::GrowBuf<int>& b, int i) {
    if (i < 0 || i >= b.size()) return 0;
    return b[i];
}
