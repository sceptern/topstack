// V69 (topstack::Str): A zero byte ends the text early.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    topstack::Str z = "ab\0cd";
    char c = z[3]; std::putchar(c);
}
int main() { top(1); }
