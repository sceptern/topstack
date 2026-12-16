#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// A lambda captures a TopStack-side int by reference. Before V23 it was mutable and so stayed
// ordinary code, and was rejected; since V23 mutable lambdas are certified code, and this
// one is safe: it sets i, and the access tests i against the size.
void captured(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(1)) return;
    int i = 0;
    auto later = [&]() mutable { i = n; };
    later();
    if (i < b.size()) {
        b[i] = 2;
    }
}
