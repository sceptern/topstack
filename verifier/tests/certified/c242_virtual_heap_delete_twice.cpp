// V94: a double delete through the base: HeapPool stops the program
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
namespace {
struct Shape { int id = 0; virtual int area() const { return 0; } };
struct Circle : Shape { int r = 0; int area() const override { return 3 * r; } };
struct Square : Shape { int w = 0; int area() const override { return w * w; } };
}
void topstack_main() {
    topstack::Scope s;
    Shape* c = topstack::heap_new<Circle>(); c->id = 2; int a = c->id; topstack::heap_delete(c); topstack::heap_delete(c);
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
