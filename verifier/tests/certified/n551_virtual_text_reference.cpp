// V102: a reference to a text field may outlive the object
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/str.hpp>
namespace {
struct Shape { topstack::Str label; virtual const topstack::Str& name() const { return label; } };
struct Circle : Shape { const topstack::Str& name() const override { return label; } };
}
void topstack_main() {
    topstack::Scope s;
    Shape* a = topstack::heap_new<Circle>(); topstack::Str x = a->name(); x.write(stdout);
}
int main() { topstack_main(); return 0; }
