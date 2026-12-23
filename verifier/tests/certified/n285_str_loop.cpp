// V69 (topstack::Str): Counted before the read.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    while (i < s.size()) { i++; char c = s[i]; std::putchar(c); }
}
int main() { top(1); }
