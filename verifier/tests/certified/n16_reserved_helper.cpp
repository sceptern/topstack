#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
int __twice(int a) { return a; }
void ok(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
}
