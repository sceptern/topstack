// V98: the same for an element
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
static char at0(topstack::Str x) { return x[0]; }
void root(int n) {
    if (n < 2 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int k = 0; k < n; ++k) { if (!a.push(k)) return; }
    topstack::Str s = "abc";
    topstack::GrowBuf<topstack::Str> g; if (!g.push(s)) return;
    s.clear();
    char c = at0(g[0]); int r = c;
    std::cout << r;
}
int main() { root(9); return 0; }
