// V98: a string that shares its text may have grown, never shrunk, here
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
    topstack::Str s = "abc";
    topstack::Str t = s;
    t += "de";
    char c = s[2]; char d = t[4];
    int r = c ^ d;
    std::cout << r;
}
int main() { root(9); return 0; }
