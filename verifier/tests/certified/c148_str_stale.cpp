// V69 (topstack::Str): A string of a Scope that closed: every use is checked by the library, so no use is a fault.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i > 0) { topstack::Scope in; topstack::Str u = "inner"; t = u; }
    if (t.alive()) { t.write(stdout); }
}
int main() { top(1); }
