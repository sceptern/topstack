#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// An early return of a value the function's type does not hold without a cast.
int half(double d) {
    if (d < 0.0) return 0;
    return d / 2.0;
}
void run(int n) {
    topstack::GrowBuf<int> b;
    int h = half(n * 1.0);
    if (!b.push(h)) return;
}
