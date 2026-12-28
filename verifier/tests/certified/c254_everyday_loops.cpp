// V98: for loops of any shape, do, switch, and names used twice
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
    for (std::size_t i = 0; i < a.size(); i++) { if (a[i] == 3) continue; s += a[i]; }
    for (int i = n - 1; i >= 0; i--) { s ^= a[i]; }
    for (int i = 0, j = n - 1; i < j; i++, j--) { int t = a[i]; a[i] = a[j]; a[j] = t; }
    for (int i = 0; i + 1 < n; i += 2) { int t = a[i + 1]; if (t == 7) break; s += t; }
    int k = 0;
    do { if (a[k] == 5) { k += 2; continue; } k++; } while (k < n);
    switch (s & 3) { case 0: s = a[0]; break; case 1: case 2: s = a[1]; break; default: s = 4; }
    std::printf("%d %d\n", s, a[n - 1]);
}
int main() { root(9); return 0; }
