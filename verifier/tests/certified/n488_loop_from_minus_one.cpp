// V98: a loop from a variable that may be below 0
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
    int z = 0;
    for (int i = a[0] - 1; i < n; i++) { z ^= a[i]; }
    std::cout << z;
}
int main() { root(9); return 0; }
