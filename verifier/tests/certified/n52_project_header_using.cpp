#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

#include "n52_using_header.hpp"
// A project header with a namespace-scope using-directive could change which function
// a call in certified code means.
void with_header(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
}
