// V93: a constructor divides by its argument
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n; A(int v) : n(10 / v) {} virtual int f() const { return n; } };
}
void topstack_main() {
    topstack::Scope s;
    A* c = topstack::make<A>(0); if (!c) return; int a = c->f();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
