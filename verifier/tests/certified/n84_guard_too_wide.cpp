#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// The guard lets through values an int cannot hold.
void bucket(int n) {
    topstack::GrowBuf<int> b;
    double x = n * 1.5;
    if (x >= 0 && x < 4294967296.0) {
        int i = static_cast<int>(x);
        if (!b.push(i)) return;
    }
}
