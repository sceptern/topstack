// V69 (topstack::Str): Cleared in the loop, then read.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    while (i < s.size()) { if (s[i] == 'e') { t.clear(); } char c = s[i]; std::putchar(c); i++; }
}
int main() { top(1); }
