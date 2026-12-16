#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
void bad(int n) {
    topstack::GrowBuf<int> b;
    int x = n;
    x = x + 1;
    if (!b.push(x)) return;
}
