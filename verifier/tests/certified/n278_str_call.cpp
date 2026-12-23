// V69 (topstack::Str): Cleared by a call.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
static void wipe(topstack::Str x) { x.clear(); }
void top(int i) {
    topstack::Scope sc;
    topstack::Str s = "hello";
    topstack::Str t = s;
    if (i < 0) return;
    if (i < s.size()) { wipe(t); char c = s[i]; std::putchar(c); }
}
int main() { top(1); }
