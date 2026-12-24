#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A void helper that returns when a push fails: its caller cannot tell (V14: an early
// `return;` is fine in itself; V76: write std::abort(), or return bool to report it).
void fill(topstack::GrowBuf<int>& b, int n) {
    if (n < 0) return;
    if (!b.push(n)) return;
}

void fill_demo(int n) {
    topstack::GrowBuf<int> b;
    fill(b, n);
}
