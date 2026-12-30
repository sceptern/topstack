// V102: a class of the file with the name of the text class
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Str { int* p = nullptr; int first() const { return *p; } };
struct Shape { Str label; virtual Str name() const { return label; } };
struct Circle : Shape { Str name() const override { return label; } };
}
void topstack_main() {
    topstack::Scope s;
    Shape* a = topstack::make<Circle>(); if (!a) return; Str x = a->name(); int k = x.first(); std::printf("%d\n", k);
}
int main() { topstack_main(); return 0; }
