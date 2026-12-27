// V93: the same through a plain method
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n; A() : n(0) { n = go(); } int go() { int x = f(); return x; } virtual int f() { return 1; } };
struct B : A { int d = 0; int f() override { return 10 / d; } };
}
void topstack_main() {
    topstack::Scope s;
    B* c = topstack::make<B>(); if (!c) return; int a = c->n;
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
