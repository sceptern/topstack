#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// Converting a double to int without a range check: undefined in C++ when it does not fit.
void bucket(int n) {
    topstack::GrowBuf<int> b;
    double x = n * 1.5;
    int i = static_cast<int>(x);
    if (!b.push(i)) return;
}
