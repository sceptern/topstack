#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// A void function that calls itself and that nothing certified calls: a recursive root.
void countdown(int n) {
    topstack::GrowBuf<int> b;
    if (n > 0) {
        if (!b.push(n)) return;
        countdown(n - 1);
    }
}
