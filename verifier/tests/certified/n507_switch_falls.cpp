// V98: a case that falls into the next is left as it is
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void root(int n) {
    if (n < 2 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int k = 0; k < n; ++k) { if (!a.push(k)) return; }
    int s = 0;
    switch (n & 1) { case 0: s = n; case 1: s += a[s]; break; default: break; }
    std::cout << s;
}
int main() { root(9); return 0; }
