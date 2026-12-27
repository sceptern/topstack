// V93: a name that means something else after the class
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n = 0; virtual int f() const; };
int two(long k) { return 1; }
}
int A::f() const { return 10 / two(n); }
namespace {
int two(int k) { return 0; }
}
void topstack_main() {
    topstack::Scope s;
    A* c = topstack::make<A>(); if (!c) return; int a = c->f(); int z = two(1);
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
