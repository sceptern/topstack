// V102: a method that gives a text back, called through null
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/str.hpp>
namespace {
struct Shape { topstack::Str label; virtual topstack::Str name() const { return "box"; } };
struct Circle : Shape { topstack::Str name() const override { return "circle"; } };
}
void topstack_main() {
    topstack::Scope s;
    Shape* a = nullptr; topstack::Str x = a->name(); x.write(stdout);
}
int main() { topstack_main(); return 0; }
