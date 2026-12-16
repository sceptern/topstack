#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
void bad(int n) {
    topstack::GrowBuf<char> b;
    char c = n;
    if (!b.push(c)) return;
}
