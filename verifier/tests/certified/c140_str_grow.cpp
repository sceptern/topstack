// V69 (topstack::Str): A string that grows, also through another name, keeps what was in range in range.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    if (i < s.size()) { s += "x"; t += 'c'; char c = s[i]; std::putchar(c); }
}
int main() { top(1); }
