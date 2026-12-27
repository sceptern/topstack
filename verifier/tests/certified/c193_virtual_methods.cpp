// V91: plain methods, this->, Shape::area() and (*p).area()
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area(int k) { return k; } int go(int k) { int x = area(k); return x + 1; } int name() { return id; } };
struct Circle : Shape { int r = 0; int area(int k) override { int b = Shape::area(1); return this->r + r * k + b + id; } int twice(int k) { int a = area(k); int b = this->area(k); return a + b; } };
}
void topstack_main() {
    topstack::Scope s;
    Circle* c = topstack::make<Circle>(); if (!c) return;
    c->r = 2; c->id = 7;
    Shape* p = c;
    int a = p->go(3); int b = c->twice(2); int d = c->name(); int e = p->Shape::area(5); int f = (*p).area(1);
    std::printf("%d %d %d %d %d\n", a, b, d, e, f);
}
int main() { topstack_main(); return 0; }
