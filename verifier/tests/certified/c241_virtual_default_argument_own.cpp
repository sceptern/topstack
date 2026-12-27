// V93: the safe twin of n449: called through a pointer to B, f gets its own 5
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
namespace {
struct A { int n = 0; virtual int f(int k = 0) const { return k; } };
struct B : A { int f(int k = 5) const override { return 10 / k; } };
}
void topstack_main() {
    topstack::Scope s;
    B* c = topstack::make<B>(); if (!c) return;
    const B* p = c;
    int a = p->f();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
