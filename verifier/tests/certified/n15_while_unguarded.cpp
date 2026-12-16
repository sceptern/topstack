#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
void bad(int n) {
    topstack::GrowBuf<char> b;
    if (!b.push('x')) return;
    int i = 0;
    while (i < n) {
        b[i] = 'y';
        if (__builtin_add_overflow(i, 1, &i)) return;
    }
}
