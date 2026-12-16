#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// A double used as an index: C++ converts it to an integer implicitly.
void index(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(7)) return;
    double d = n * 0.5;
    if (d >= 0 && d < 1) {
        int v = b[d];
        if (!b.push(v)) return;
    }
}
