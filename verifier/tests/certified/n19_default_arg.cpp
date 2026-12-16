#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
bool put(topstack::GrowBuf<int>& b, int v, int w = 3);
bool put(topstack::GrowBuf<int>& b, int v, int w) {
    if (!b.push(v)) return false;
    return true;
}
void ok(int n) {
    topstack::GrowBuf<int> b;
    if (!put(b, n)) return;
}
