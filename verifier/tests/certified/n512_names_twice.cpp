// V98: the second t is past the end, not the first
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
    if (n > 5) { int t = a[0]; s += t; }
    if (n > 6) { int t = n; s += a[t]; }
    std::cout << s;
}
int main() { root(9); return 0; }
