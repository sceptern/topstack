// V93: a parameter with the name of a field
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int r; int s; A(int r, int s) : r(r), s(r + s) {} virtual int f() const { return r * s; } };
}
void topstack_main() {
    topstack::Scope s;
    A* n = topstack::make<A>(2, 3); if (!n) return; int a = n->f();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
