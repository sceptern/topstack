// V98: the function that is given a copy clears the text
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
static void wipe(topstack::Str x) { x.clear(); }
void root(int n) {
    if (n < 2 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int k = 0; k < n; ++k) { if (!a.push(k)) return; }
    topstack::Str s = "abc";
    wipe(s);
    char c = s[0]; int r = c;
    std::cout << r;
}
int main() { root(9); return 0; }
