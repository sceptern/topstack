// V98: i reaches the root and one more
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
    topstack::GrowBuf<int> y; for (int k = 0; k < 31; ++k) { if (!y.push(0)) return; }
    int i = 0;
    while (i * i <= n) { i++; y[i] = 1; }
}
int main() { root(9); return 0; }
