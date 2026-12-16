#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
void bad(int n) {
    topstack::GrowBuf<int> b;
    int* p = nullptr;
    *p = n;
}
