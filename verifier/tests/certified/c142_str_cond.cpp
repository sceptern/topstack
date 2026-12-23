// V69 (topstack::Str): s[i] in conditions, after the test that covers it.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    unsigned long long k = 0;
    while (k < s.size() && (s[k] != 'l' || s[k] == 'q')) { k++; }
    if (k + 1 < s.size() && s[k + 1] == 'l') { s.write(stdout); }
}
int main() { top(1); }
