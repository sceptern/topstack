// V102: a text field with a first value: the copy would start with an empty one
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/str.hpp>
namespace {
struct Shape { topstack::Str label = "abc"; virtual topstack::Str name() const { return label; } };
struct Circle : Shape { topstack::Str name() const override { return "circle"; } };
}
void topstack_main() {
    topstack::Scope s;
    Shape* a = topstack::heap_new<Shape>(); topstack::Str x = a->name(); int k = 6 / static_cast<int>(x.size()); std::printf("%d\n", k);
}
int main() { topstack_main(); return 0; }
