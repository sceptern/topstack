#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
void bad(int n) {
    topstack::GrowBuf<int> b;
    int x = 0;
    __builtin_mul_overflow(n, n, &x);
    if (!b.push(x)) return;
}
