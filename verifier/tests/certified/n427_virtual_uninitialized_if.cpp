// V93: a field set only sometimes
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n; A(int v) { if (v > 5) { n = v; } } virtual int f() const { return n; } };
}
void topstack_main() {
    topstack::Scope s;
    A* c = topstack::make<A>(3); if (!c) return; int a = c->f();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
