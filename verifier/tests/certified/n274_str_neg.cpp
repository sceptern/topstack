// V69 (topstack::Str): May be negative.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < static_cast<int>(s.size())) { char c = s[i]; std::putchar(c); }
}
int main() { top(1); }
