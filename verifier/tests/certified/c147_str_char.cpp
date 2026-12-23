// V69 (topstack::Str): Numbers to chars.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    int k = 65 + i;
    char c = static_cast<char>(k);
    s += c;
    s += static_cast<char>(k + 1);
    s.write(stdout);
}
int main() { top(1); }
