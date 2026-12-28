// V98: i >= -1 lets -1 in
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
    for (int i = n - 1; i >= -1; i--) { s ^= a[i]; }
    std::cout << s;
}
int main() { root(9); return 0; }
