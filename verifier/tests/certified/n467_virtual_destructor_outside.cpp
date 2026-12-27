// V93: the same, written outside the class
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n = 0; virtual ~A(); virtual int f() const { return n; } };
}
A::~A() { n = 10 / n; }
void topstack_main() {
    topstack::Scope s;
    A* c = topstack::make<A>(); if (!c) return; int a = c->f();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
