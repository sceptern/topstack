// V91: a plain method of the base calls the override that divides by zero
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area(int k) { return k; } int go(int k) { int x = area(k); return x; } };
struct Circle : Shape { int r = 0; int area(int k) override { return 10 / k; } };
}
void topstack_main() {
    topstack::Scope s;
    Circle* c = topstack::make<Circle>(); if (!c) return;
    int a = c->go(0);
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
