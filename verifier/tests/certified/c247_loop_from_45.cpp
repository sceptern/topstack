// V98: a loop starts at its first value: t is always i - 45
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
    topstack::GrowBuf<int> y;
    for (int k = 0; k < 20; ++k) { if (!y.push(0)) return; }
    int t = 0;
    for (int i = 45; i < 65; i++) { y[t] = i; t++; }
}
int main() { root(9); return 0; }
