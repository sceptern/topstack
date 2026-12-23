// V69 (topstack::Str): Read when empty.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    s = s.substr(i, 2);
    if (s.empty()) { char c = s[0]; std::putchar(c); }
}
int main() { top(1); }
