#define EARLY 1
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

void early(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
}
