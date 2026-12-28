// V98: continue steps first, past the end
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
    for (int i = 0; i < n; i += 2) { if (a[i] == 3) continue; s ^= a[i + 1]; }
    std::cout << s;
}
int main() { root(9); return 0; }
