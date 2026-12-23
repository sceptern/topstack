// V69 (topstack::Str): Two comparisons of the same strings may differ: one changed in between.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    topstack::GrowBuf<int> v;
    if (s == t) { t += "x"; if (s != t) { int j = v[0]; s.append_int(j); } }
}
int main() { top(1); }
