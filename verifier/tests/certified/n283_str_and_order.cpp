// V69 (topstack::Str): Read before the test.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    if (s[i] == 'a' && i < s.size()) { s += "b"; }
}
int main() { top(1); }
