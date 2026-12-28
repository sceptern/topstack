// V98: a string that came through a function pointer, then cleared
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
static char at0(topstack::Str x) { return x[0]; }
static topstack::Str lit(int k) { return "abc"; }
static char viaptr(topstack::Str (*f)(int)) { topstack::Str t; t = f(1); t.clear(); return at0(t); }
void root(int n) { topstack::Scope sc; char c = viaptr(lit); std::printf("%%d\n", c); }
int main() { root(1); }
