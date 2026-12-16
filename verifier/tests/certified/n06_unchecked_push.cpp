#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
void bad(int n) {
    topstack::GrowBuf<int> b;
    b.push(n);
    b[0] = 1;
}
