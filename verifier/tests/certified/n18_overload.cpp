#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
bool twice(int a) { return true; }
bool twice(char a) { return true; }
void ok(int n) {
    topstack::GrowBuf<int> b;
    if (!twice(n)) return;
    if (!b.push(n)) return;
}
