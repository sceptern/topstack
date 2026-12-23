// V69 (topstack::Str): Cleared after the test.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    if (i < s.size()) { s.clear(); char c = s[i]; std::putchar(c); }
}
int main() { top(1); }
