// V69 (topstack::Str): A char may be negative.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    topstack::GrowBuf<int> v;
    int k = 0;
    while (k < 200) { if (!v.push(k)) return; k++; }
    if (0 < s.size()) { char c = s[0]; int j = c; if (j < static_cast<int>(v.size())) { v[j] = 1; } }
}
int main() { top(1); }
