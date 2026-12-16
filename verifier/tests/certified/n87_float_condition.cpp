#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// A double used directly as a condition.
void test(int n) {
    topstack::GrowBuf<int> b;
    double d = n * 0.5;
    if (d) {
        if (!b.push(1)) return;
    }
}
