// V93: the same through a pointer to the class in the middle
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n = 0; virtual int f() const { return 1; } };
struct B : A { int f() const override { return 2; } };
struct C : B { int f() const override { return 10 / n; } };
}
void topstack_main() {
    topstack::Scope s;
    C* c = topstack::make<C>(); if (!c) return; B* p = c; int a = p->f();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
