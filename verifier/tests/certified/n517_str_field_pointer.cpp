// V98: the same into a field
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
static char at0(topstack::Str x) { return x[0]; }
static topstack::Str lit(int k) { return "abc"; }
struct P { topstack::Str s; int k = 0; };
static char viaptr(topstack::Str (*f)(int)) { P p; p.s = f(1); topstack::Str t = p.s; t.clear(); return at0(p.s); }
void root(int n) { topstack::Scope sc; char c = viaptr(lit); std::printf("%%d\n", c); }
int main() { root(1); }
