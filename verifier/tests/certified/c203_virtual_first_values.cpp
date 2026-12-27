// V91: first values of fields in every spelling
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int a = -1; long long b = 0x1F'FLL; double c = 1.5e-3; bool d = true; int e = (7); int* f = NULL; unsigned g{3u}; virtual int area() const { return a + e; } };
struct Circle : Shape { int r = 4; int area() const override { return a + r; } };
}
void topstack_main() {
    topstack::Scope s;
    Circle* c = topstack::make<Circle>(); if (!c) return;
    const Shape* p = c; int a = p->area(); long long l = c->b; double z = c->c; std::printf("%lld %f\n", l, z);
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
