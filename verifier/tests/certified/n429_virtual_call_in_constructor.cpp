// V93: a virtual call in a constructor runs the base's function, not the override
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n; A() : n(0) { n = f(); } virtual int f() { return 1; } };
struct B : A { int d = 0; int f() override { return 10 / d; } };
}
void topstack_main() {
    topstack::Scope s;
    B* c = topstack::make<B>(); if (!c) return; int a = c->n;
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
