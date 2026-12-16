#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
[[gnu::noinline]] void ok(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
}
