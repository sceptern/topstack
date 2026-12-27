// V91: a list of shapes of different classes
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area() const { return 0; } };
struct Circle : Shape { int r = 0; int area() const override { return 3 * r; } };
struct Square : Shape { int w = 0; int area() const override { return w * w; } };
}
namespace { struct Slot { const Shape* what = nullptr; Slot* next = nullptr; }; }
static int total(Slot* first) { int sum = 0; Slot* at = first; while (at != nullptr) { const Shape* w = at->what; if (w != nullptr) { int x = w->area(); sum = sum + x; } at = at->next; } return sum; }
void topstack_main() {
    topstack::Scope s;
    Circle* c = topstack::make<Circle>(); if (!c) return;
    c->r = 4;
    Square* q = topstack::make<Square>(); if (!q) return;
    q->w = 5;
    Slot* one = topstack::make<Slot>(Slot{c, nullptr}); if (!one) return; Slot* two = topstack::make<Slot>(Slot{q, one}); if (!two) return;
    int a = total(two);
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
