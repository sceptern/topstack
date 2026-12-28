// V98: what s names is changed through the other parameter
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
static char f(const topstack::Str& s, topstack::Str& t) { t = ""; return s[0]; }
void root(int n) {
    if (n < 2 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int k = 0; k < n; ++k) { if (!a.push(k)) return; }
    topstack::Str t = "abc";
    char c = f(t, t); int r = c;
    std::cout << r;
}
int main() { root(9); return 0; }
