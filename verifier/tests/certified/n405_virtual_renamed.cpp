// V91: a name in a method's body that means something else after the last class
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
static int twist(long k) { return 1; }
namespace {
struct Shape { int id = 0; virtual int area() const { return 0; } };
struct Circle : Shape { int r = 0; int area() const override { return twist(r); } };
static int twist(int k) { return 10 / k; }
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
