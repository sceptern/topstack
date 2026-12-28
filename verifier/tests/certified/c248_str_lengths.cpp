// V98: the length of a string is kept through a copy, a join, an append, a call and a return
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
static topstack::Str both(topstack::Str x, topstack::Str y) { return x + y; }
static char last(topstack::Str x) { return x[6]; }
void root(int n) {
    if (n < 2 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int k = 0; k < n; ++k) { if (!a.push(k)) return; }
    topstack::Str s = "abc";
    s = "0" + s;
    s += 'x';
    topstack::Str t = both(s, "de");
    char c = s[4]; char d = t[6]; char e = last(t);
    int r = c ^ d ^ e;
    std::cout << r;
}
int main() { root(9); return 0; }
