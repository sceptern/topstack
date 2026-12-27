// V91: one override follows a null field, read into a variable
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area() const { return 0; } };
struct Circle : Shape { int r = 0; int area() const override { return 3 * r; } };
struct Square : Shape { const int* side = nullptr; int area() const override { const int* z = side; return *z; } };
}
void topstack_main() {
    topstack::Scope s;
    Circle* c = topstack::make<Circle>(); if (!c) return;
    c->r = 4;
    Square* q = topstack::make<Square>(); if (!q) return;
    const Shape* p = q;
    int a = p->area();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
