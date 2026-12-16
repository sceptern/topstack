#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// Division by a variable needs the `if (b <= 0) return;` check right before it.
void divide(int a, int b) {
    topstack::GrowBuf<int> q;
    int r = a / b;
    if (!q.push(r)) return;
}