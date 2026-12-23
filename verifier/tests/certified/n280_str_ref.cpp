// V69 (topstack::Str): Set through a reference.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
static void reset(topstack::Str& x) { x = ""; }
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    if (i < s.size()) { reset(s); char c = s[i]; std::putchar(c); }
}
int main() { top(1); }
