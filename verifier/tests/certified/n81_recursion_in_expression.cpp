#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// A recursive value function called inside an expression.
int tri(int n) {
    int r = 0;
    if (n > 0) {
        int t = tri(n - 1);
        r = t + n;
    }
    return r;
}
void run(int n) {
    topstack::GrowBuf<int> b;
    int k = n % 100;
    int x = 1 + tri(k);
    if (!b.push(x)) return;
}
