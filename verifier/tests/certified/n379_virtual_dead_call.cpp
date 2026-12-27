// V91: a call on an object whose Scope has ended
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area() const { return 0; } };
struct Circle : Shape { int r = 0; int area() const override { return 3 * r; } };
struct Square : Shape { int w = 0; int area() const override { return w * w; } };
}
void topstack_main() {
    topstack::Scope s;
    const Shape* p = nullptr; int n = 1;
    if (n > 0) { topstack::Scope t; Circle* c = topstack::make<Circle>(); if (!c) return; p = c; }
    if (!p) return;
    int a = p->area();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
