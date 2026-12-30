// V102: an empty text field divides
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
    Shape* a = topstack::heap_new<Shape>(); topstack::Str x = a->name(); int k = static_cast<int>(x.size()); int y = 6 / k; std::printf("%d\n", y);
}
int main() { topstack_main(); return 0; }
