// V93: an object handed on before it is complete
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A;
int ask(A* p);
struct A { int n; A() : n(0) { n = ask(this); } virtual int f() { return 1; } };
struct B : A { int d = 0; int f() override { return 10 / d; } };
int ask(A* p) { if (!p) return 0; int x = p->f(); return x; }
}
void topstack_main() {
    topstack::Scope s;
    B* c = topstack::make<B>(); if (!c) return; int a = c->n;
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
