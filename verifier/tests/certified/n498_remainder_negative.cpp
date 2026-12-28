// V98: x % n may be below 0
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
    int x = a[1] * 31 - 700;
    int h = x % n;
    a[h] = 1;
}
int main() { root(9); return 0; }
