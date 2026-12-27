// V91: a class outside an unnamed namespace: another file could derive from it
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
struct C { virtual int area(int k) { return 10 / k; } };
void topstack_main() { topstack::GrowBuf<int> b; if (!b.push(1)) { return; }
C c; int a = c.area(0); std::printf("%d\n", a); }
int main() { topstack_main(); return 0; }
