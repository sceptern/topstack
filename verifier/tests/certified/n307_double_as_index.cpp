// V72: an int made from a double is in the range of int, and nothing more is known about it.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

void f(int n) {
    double x = 1.5 * n;
    topstack::Scope sc;
    topstack::GrowBuf<int> b;
    for (int k = 0; k < 10; ++k) { if (!b.push(k)) return; }
    int at = 0;
    if (x >= 0.0 && x < 2147483648.0) { at = (int)x; }
    int y = b[at];
    std::printf("%d\n", y);
}
int main() { f(12); }
