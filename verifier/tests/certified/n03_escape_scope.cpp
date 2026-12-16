#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
void bad(int n) {
    int* p = nullptr;
    topstack::Scope outer;
    if (n > 0) {
        topstack::Scope s;
        int* q = topstack::make<int>(1);
        if (!q) return;
        p = q;
    }
    *p = 3;
}
