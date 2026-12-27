// V91: the same with a macro
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
static int five() { return 5; }
namespace {
struct Shape { int id = 0; virtual int area() const { return 0; } };
struct Circle : Shape { int r = 0; int area() const override { return 10 / five(); } };
#define five() 0
struct Square : Shape { int w = 0; int area() const override { return w * w; } };
}
void topstack_main() {
    topstack::Scope s;
    Circle* c = topstack::make<Circle>(); if (!c) return;
    c->r = 4;
    Square* q = topstack::make<Square>(); if (!q) return;
    q->w = 5;
    int a = c->area();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
