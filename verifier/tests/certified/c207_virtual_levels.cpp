// V93: several levels: each call runs what C++ runs
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n = 1; virtual int f() const { return n; } virtual int g() const { return 10; } int both() const { int x = f(); int y = g(); return x + y; } virtual ~A() = default; };
struct B : A { int m = 2; int f() const override { return m; } };
struct C : B { int k = 3; int g() const override { int z = B::f(); return z + k; } };
struct D : C { int f() const final { int z = A::f(); return z + 100; } };
struct E : A { int g() const override { return 7; } };
}
void topstack_main() {
    topstack::Scope s;
    A* p = nullptr; int sum = 0; A* x0 = topstack::make<A>(); if (!x0) return; B* x1 = topstack::make<B>(); if (!x1) return; C* x2 = topstack::make<C>(); if (!x2) return; D* x3 = topstack::make<D>(); if (!x3) return; E* x4 = topstack::make<E>(); if (!x4) return;
    p = x0; int r0 = p->both(); p = x1; int r1 = p->both(); B* y = x2; int r2 = y->both(); y = x3; int r3 = y->f(); int r4 = y->g(); p = x4; int r5 = p->both(); C* w = x3; int r6 = w->both();
    std::printf("%d %d %d %d %d %d %d\n", r0, r1, r2, r3, r4, r5, r6);
}
int main() { topstack_main(); return 0; }
