// V93: a field read before it is set: the order is that of the declarations
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n; int m; A(int v) : m(v), n(m) {} virtual int f() const { return n; } };
}
void topstack_main() {
    topstack::Scope s;
    A* c = topstack::make<A>(3); if (!c) return; int a = c->f();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
