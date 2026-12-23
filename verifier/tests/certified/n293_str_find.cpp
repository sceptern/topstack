// V69 (topstack::Str): find may give npos.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    unsigned long long k = s.find('z');
    char c = s[k]; std::putchar(c);
}
int main() { top(1); }
