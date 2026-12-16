#include <topstack/grow_buf.hpp>

// A copy of a mutable lambda has its own state, from the copy on.
void run(int n) {
    topstack::GrowBuf<int> b;
    int k = 0;
    auto next = [k]() mutable -> int { k = k + 1; return k; };
    auto other = next;
    if (!b.push(next() + other())) return;
}
