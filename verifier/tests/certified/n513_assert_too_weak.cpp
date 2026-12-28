// V98: assert(n >= 0) says nothing about n - 5
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
#include <cassert>
void root(int n) {
    if (n < 2 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int k = 0; k < n; ++k) { if (!a.push(k)) return; }
    assert(n >= 0);
    int x = a[n - 5];
    std::cout << x;
}
int main() { root(9); return 0; }
