// V93: the base copied from another object, by C++'s own copy constructor
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int d = 1; virtual int f() const { return 1; } };
struct Circle : Shape { int r; Circle(const Shape* s) : Shape(*s), r(2) {} int f() const override { int k = d; return k; } };
}
void topstack_main() {
    topstack::Scope s;
    Shape* z = topstack::make<Shape>(); if (!z) return; z->d = 9000; topstack::GrowBuf<int> b; for (int i = 0; i < 5; i++) { if (!b.push(i)) return; }
    Circle* c = topstack::make<Circle>(z); if (!c) return; int i = c->d; int a = b[i];
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
