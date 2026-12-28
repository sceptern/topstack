// V98: the text of a field filled with braces was cleared after
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
struct P { topstack::Str s; int k = 0; };
static char at0(topstack::Str x) { return x[0]; }
static topstack::Str same(topstack::Str x) { return x; }
void root(int n) { topstack::Scope sc; topstack::Str s = "abc";  P p{s, 1}; s.clear(); char c = at0(p.s); std::printf("%%d\n", c); }
int main() { root(1); }
