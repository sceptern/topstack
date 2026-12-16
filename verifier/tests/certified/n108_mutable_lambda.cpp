#include <topstack/grow_buf.hpp>

// A mutable lambda keeps state between calls in its copy (V23: supported), so a call of it
// changes that state: it is called as its own statement, not inside an expression.
void run(int n) {
    topstack::GrowBuf<int> b;
    int c = 0;
    auto next = [c]() mutable -> int { c = c + 1; return c; };
    for (int i = 0; i < n; i++) {
        if (!b.push(next())) return;
    }
}
