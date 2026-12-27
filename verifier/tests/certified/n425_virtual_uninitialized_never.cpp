// V93: a field that no constructor sets
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n; int m; A(int v) : m(v) {} virtual int f() const { return n; } };
}
void topstack_main() {
    topstack::Scope s;
    A* c = topstack::make<A>(3); if (!c) return; int a = c->f();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
