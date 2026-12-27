// V93: default arguments are the ones of the class the pointer has
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { virtual int f(int k = 3) const { return k; } virtual ~A() {} };
struct B : A { int f(int k = 50) const override { return k * 2; } };
}
void topstack_main() {
    topstack::Scope s;
    B* b = topstack::make<B>(); if (!b) return; A* p = b; int r0 = b->f(); int r1 = p->f(); int r2 = p->f(1); std::printf("%d %d %d\n", r0, r1, r2);
}
int main() { topstack_main(); return 0; }
