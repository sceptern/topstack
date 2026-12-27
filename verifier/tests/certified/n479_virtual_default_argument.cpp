// V93: a default argument is the one of the class the pointer has: B's f gets A's 0 here, and divides by it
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
    const A* p = c;
    int a = p->f();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
