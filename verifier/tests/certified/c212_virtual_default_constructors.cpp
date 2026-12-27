// V93: constructors that nobody writes, which run the base's
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n; A() : n(4) {} virtual int f() const { return n; } };
struct B : A { int m = 2; int f() const override { return n + m; } };
struct C : B { int k; C() { k = 9; } explicit C(int v) : k(v) {} int f() const override { return n + m + k; } };
}
void topstack_main() {
    topstack::Scope s;
    B* b = topstack::make<B>(); if (!b) return; C* c = topstack::make<C>(); if (!c) return; C* d = topstack::make<C>(5); if (!d) return; B o; C w; int r0 = b->f(); int r1 = c->f(); int r2 = d->f(); int r3 = o.f(); int r4 = w.f(); std::printf("%d %d %d %d %d\n", r0, r1, r2, r3, r4);
}
int main() { topstack_main(); return 0; }
