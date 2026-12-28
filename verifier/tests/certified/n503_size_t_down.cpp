// V98: a std::size_t is never below 0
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
    for (std::size_t i = a.size() - 1; i >= 0; i--) { s ^= a[i]; }
    std::cout << s;
}
int main() { root(9); return 0; }
