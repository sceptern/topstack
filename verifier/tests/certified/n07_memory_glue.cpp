#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
void ok(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
}
void legacy(int* a, int i) { a[i] = 1; }
