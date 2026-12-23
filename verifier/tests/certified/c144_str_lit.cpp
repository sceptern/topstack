// V69 (topstack::Str): Escapes in literals; the length of a literal is known.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    topstack::Str z = "ab\n\"c\\?";
    char c = z[5]; std::putchar(c);
    z[0] = '\t';
    z.write(stdout);
}
int main() { top(1); }
