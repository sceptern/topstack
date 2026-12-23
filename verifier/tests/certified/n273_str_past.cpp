// V69 (topstack::Str): One past the end.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    if (i < static_cast<int>(s.size()) + 1) { char c = s[i]; std::putchar(c); }
}
int main() { top(1); }
