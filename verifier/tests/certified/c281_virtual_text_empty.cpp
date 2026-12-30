// V102: a text field starts empty and is set from outside
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/str.hpp>
namespace {
struct Shape { topstack::Str label; virtual topstack::Str name() const { return label; } };
struct Circle : Shape { topstack::Str name() const override { return "circle"; } };
}
void topstack_main() {
    topstack::Scope s;
    Shape* a = topstack::heap_new<Shape>(); topstack::Str x = a->name(); int k = static_cast<int>(x.size()); std::printf("%d\n", k);
    a->label = "box"; topstack::Str y = a->name(); y.write(stdout);
    Shape* b = topstack::heap_new<Circle>(); topstack::Str z = b->name(); z.write(stdout);
}
int main() { topstack_main(); return 0; }
