// V69 (topstack::Str): The loop condition reads first.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    while (s[i] != 'x' && i < s.size()) { i++; }
}
int main() { top(1); }
