// V91: an attribute the compiler would trust
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area(int k) { return k; }  };
struct Circle : Shape { int r = 0; [[gnu::pure]] int area(int k) override { return r; } };
}
void topstack_main() {
    topstack::Scope s;
    Circle* c = topstack::make<Circle>(); if (!c) return;
    int a = c->area(1);
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
