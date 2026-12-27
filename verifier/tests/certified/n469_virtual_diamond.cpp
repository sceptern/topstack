// V93: two bases with a common one
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n = 0; virtual int f() const { return n; } };
struct B : A { };
struct C : A { };
struct D : B, C { };
}
void topstack_main() {
    topstack::Scope s;
    D* c = topstack::make<D>(); if (!c) return; int a = 0;
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
