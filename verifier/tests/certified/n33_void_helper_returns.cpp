#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A void helper cannot fail: a push that fails has nowhere to report it (V14: an early
// `return;` is fine in itself; make the helper return bool to report the failure).
void fill(topstack::GrowBuf<int>& b, int n) {
    if (n < 0) return;
    if (!b.push(n)) return;
}

void fill_demo(int n) {
    topstack::GrowBuf<int> b;
    fill(b, n);
}
