// V93: two constructors with one parameter
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n; A(int v) : n(v) {} A(double v) : n(0) {} virtual int f() const { return 10 / n; } };
}
void topstack_main() {
    topstack::Scope s;
    A* c = topstack::make<A>(2.5); if (!c) return; int a = c->f();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
