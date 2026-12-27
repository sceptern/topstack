// V91: a method that hides its base's instead of overriding it
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area(int k) { return k; }  };
struct Circle : Shape { int r = 0; int area(long k) { return 2; } };
}
void topstack_main() {
    topstack::Scope s;
    Circle* c = topstack::make<Circle>(); if (!c) return;
    int a = c->area(1);
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
