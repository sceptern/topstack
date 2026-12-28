// V98: the text that was returned is cleared before it is read
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
static topstack::Str same(topstack::Str x) { return x; }
void root(int n) {
    if (n < 2 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int k = 0; k < n; ++k) { if (!a.push(k)) return; }
    topstack::Str s = "abc";
    topstack::Str t = same(s);
    s.clear();
    char c = t[0]; int r = c;
    std::cout << r;
}
int main() { root(9); return 0; }
