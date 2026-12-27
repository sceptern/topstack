// V93: a method that hides one two levels up
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n = 0; virtual int f(int k) const { return n; } };
struct B : A { };
struct C : B { int f(long k) const { return 1; } };
}
void topstack_main() {
    topstack::Scope s;
    C* c = topstack::make<C>(); if (!c) return; int a = c->f(1);
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
