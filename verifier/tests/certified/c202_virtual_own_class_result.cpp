// V91: an override that returns its own class
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual Shape* self() { return this; } };
struct Circle : Shape { int r = 6; Circle* self() override { return this; } };
}
void topstack_main() {
    topstack::Scope s;
    Circle* c = topstack::make<Circle>(); if (!c) return;
    Circle* d = c->self(); if (!d) return; Shape* p = c; Shape* e = p->self(); if (!e) return; int a = d->r + e->id;
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
