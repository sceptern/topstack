// V91: virtual inheritance
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int a = 0; virtual int f() { return 1; } };
struct C : virtual A { int f() override { return 2; } };
}
void topstack_main() {
    topstack::Scope s;
    C* c = topstack::make<C>(); if (!c) return; int a = c->f();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
