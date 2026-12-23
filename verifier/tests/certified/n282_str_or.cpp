// V69 (topstack::Str): Read where the test failed.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    if (i < s.size() || s[i] == 'a') { s += "b"; }
}
int main() { top(1); }
