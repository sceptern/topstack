// V69 (topstack::Str): A loop whose condition reads the string, with continue.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    while (i < s.size() && s[i] != 'z') { if (s[i] == 'l') { i++; continue; } char c = s[i]; std::putchar(c); i++; }
}
int main() { top(1); }
