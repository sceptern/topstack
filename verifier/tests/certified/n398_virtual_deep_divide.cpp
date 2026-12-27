// V93: the override two levels down divides by zero, and the class made inherits it
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n = 0; virtual int f() const { return 1; } };
struct B : A { int f() const override { return 2; } };
struct C : B { int f() const override { return 10 / n; } };
struct D : C { int m = 0; };
}
void topstack_main() {
    topstack::Scope s;
    D* c = topstack::make<D>(); if (!c) return; A* p = c; int a = p->f();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
