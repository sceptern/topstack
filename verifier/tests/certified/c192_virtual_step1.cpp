// V91: virtual functions, one level of inheritance
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
// Smaller first step: no recursion, no constructor, one level of inheritance.
namespace {
struct Shape { int id = 0; virtual int area() const { return 0; } };
struct Circle : Shape { int r = 0; int area() const override { return 3 * r; } };
struct Square : Shape { int w = 0; int area() const override { return w * w; } };
}
void topstack_main() {
    topstack::Scope s;
    Circle* c = topstack::make<Circle>(); if (!c) return;
    c->r = 4;
    Square* q = topstack::make<Square>(); if (!q) return;
    q->w = 5;
    const Shape* p = c;
    int a = p->area();
    p = q;
    int b = p->area();
    std::printf("%d %d\n", a, b);
}
int main() { topstack_main(); return 0; }
