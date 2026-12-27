// V91: a class that keeps its base's function, which divides by zero
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area(int k) { return 10 / k; } };
struct Circle : Shape { int r = 0; };
}
void topstack_main() {
    topstack::Scope s;
    Circle* c = topstack::make<Circle>(); if (!c) return;
    int a = c->area(0);
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
