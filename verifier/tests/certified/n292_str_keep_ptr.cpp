// V69 (topstack::Str): A pointer into a string.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    char* c = &s[0];
    s.free();
    *c = 'x';
}
int main() { top(1); }
