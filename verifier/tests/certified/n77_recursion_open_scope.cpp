#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// The recursive call happens while this activation's GrowBuf is still open.
bool depth_sum(int& acc, int n) {
    if (n > 0) {
        topstack::GrowBuf<int> tmp;
        if (!tmp.push(n)) return false;
        if (!depth_sum(acc, n - 1)) return false;
        acc = acc + n;
    }
    return true;
}
void run(int n) {
    topstack::GrowBuf<int> b;
    int t = 0;
    if (!depth_sum(t, n % 50)) return;
    if (!b.push(t)) return;
}
