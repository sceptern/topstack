// V98: the text of a field was cleared after it was stored
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
struct P { topstack::Str s; int k = 0; };
static char at0(topstack::Str x) { return x[0]; }
void root(int n) {
    if (n < 2 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int k = 0; k < n; ++k) { if (!a.push(k)) return; }
    topstack::Str s = "abc";
    P p;
    p.s = s;
    s.clear();
    topstack::Str t = p.s;
    char c = at0(t); int r = c;
    std::cout << r;
}
int main() { root(9); return 0; }
