// V93: a constructor that divides by zero, run by heap_new
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
namespace {
struct A { int n; A(int v) : n(10 / v) {} virtual int f() const { return n; } };
}
void topstack_main() {
    topstack::Scope s;
    A* c = topstack::heap_new<A>(0); int a = c->f();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
