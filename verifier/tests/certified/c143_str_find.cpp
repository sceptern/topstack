// V69 (topstack::Str): find gives any position: it is tested before it is used.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    unsigned long long k = s.find('l');
    if (k < s.size()) { char c = s[k]; std::putchar(c); }
    unsigned long long q = s.find("lo", 1); if (q == 3) { t = "found"; } t.write(stdout);
}
int main() { top(1); }
