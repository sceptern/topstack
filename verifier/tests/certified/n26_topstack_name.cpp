#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
bool make(topstack::GrowBuf<int>& b, int v) {
    if (!b.push(v)) return false;
    return true;
}
void ok(int n) {
    topstack::GrowBuf<int> b;
    if (!make(b, n)) return;
}
