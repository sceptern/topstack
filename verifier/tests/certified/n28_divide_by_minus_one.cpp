#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// Division by the literal -1 overflows for INT_MIN.
void negate(int a) {
    topstack::GrowBuf<int> q;
    int r = a / -1;
    if (!q.push(r)) return;
}