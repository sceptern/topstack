// V69 (topstack::Str): A view of a string that was freed.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    std::string_view w = s.view();
    s.free();
    std::putchar(w[0]);
}
int main() { top(1); }
