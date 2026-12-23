// V69 (topstack::Str): A Str set through a reference; comparisons, substr, pop_back, alive, append_int.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
static void reset(topstack::Str& x) { x = "y"; }
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    reset(s); s.write(stdout); if (s == "y") { t = s.substr(0, 1); } if (s < t || t > "b") { s.pop_back(); } if (s.alive()) { t.append_int(4); }
}
int main() { top(1); }
