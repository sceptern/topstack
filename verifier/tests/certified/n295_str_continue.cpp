// V69 (topstack::Str): The position moved by more than the test covers.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    while (i < s.size() && s[i] != 'z') { if (i == 2) { i += 9; continue; } char c = s[i]; std::putchar(c); i += 1; char d = s[i]; std::putchar(d); }
}
int main() { top(1); }
