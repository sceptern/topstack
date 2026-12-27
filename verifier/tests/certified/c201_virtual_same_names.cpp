// V91: locals, parameters, functions and other structs with the names of fields and methods
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area(int k) { return k; }  };
struct Circle : Shape { int r = 0; int area(int id) override { int r = id + 1; return this->r + r; } };
}
static int area(int r) { return r + 1; }
namespace { struct Other { int r = 0; int id = 0; }; }
void topstack_main() {
    topstack::Scope s;
    Circle* c = topstack::make<Circle>(); if (!c) return;
    Other o{3, 4}; int r = area(o.r); int id = o.id; Shape* p = c; int a = p->area(r + id);
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
