// V69 (topstack::Str): Ordinary code runs between the test and the read, and may hold the string.
#include <cstdio>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void f(topstack::Str in, int i) {
    if (i < 0) return;
    if (i < in.size()) {
        std::puts("ordinary code runs here");
        char c = in[i];
        std::putchar(c);
    }
}
int main() { f(topstack::Str::keep("abc"), 1); }
