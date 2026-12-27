// V93: the override that divides by zero is in an abstract class in the middle, and the class that is made inherits it
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
namespace {
struct A { int n = 0; virtual int f() const { return 1; } virtual int g() const = 0; };
struct B : A { int f() const override { return 10 / n; } };
struct C : B { int g() const override { return 2; } };
}
void topstack_main() {
    topstack::Scope s;
    C* c = topstack::make<C>(); if (!c) return;
    const A* p = c;
    int a = p->f();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
