#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// The guard holds for x, but the branch changes x before converting it.
void bucket(int n) {
    topstack::GrowBuf<int> b;
    double x = n * 1.5;
    if (x >= 0 && x < 100) {
        x = x * 1.0e10;
        int i = static_cast<int>(x);
        if (!b.push(i)) return;
    }
}
