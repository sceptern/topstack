// V98: the place was good before the buffer shrank
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
static int least(topstack::GrowBuf<int>& a, int p) {
    if (p + 1 >= a.size()) { return p; }
    int r = least(a, p + 1);
    return r;
}
void root(int n) {
    if (n < 2 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int k = 0; k < n; ++k) { if (!a.push(k)) return; }
    int m = least(a, 0);
    a.truncate(1);
    int v = a[m];
    std::cout << v;
}
int main() { root(9); return 0; }
