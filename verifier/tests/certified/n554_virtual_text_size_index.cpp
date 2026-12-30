// V102: a virtual function that gives a text back may give any of them: its length is not known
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
    topstack::GrowBuf<int> b; for (int i = 0; i < 6; i++) { if (!b.push(i)) std::abort(); }
    Shape* a = topstack::heap_new<Circle>(); a->label = "a long label"; topstack::Str x = a->name(); int k = static_cast<int>(x.size()); int y = b[k]; std::printf("%d\n", y);
}
int main() { topstack_main(); return 0; }
