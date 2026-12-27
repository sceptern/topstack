// V94: an object found through a pointer to its base is deleted, and a leftover pointer used
#include <cstdio>
#include <cstdlib>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
namespace {
struct Shape { int k = 1; virtual int area() const = 0; };
struct Circle : Shape { int r = 2; int area() const override { return 3 * r; } };
}
struct Slot { Shape* p = nullptr; };
void topstack_main() {
    topstack::Scope s;
    Circle* c = topstack::heap_new<Circle>();
    Slot k; Slot j;
    Shape* q = c;
    k.p = q; j.p = q;
    Shape* d = k.p;
    if (d) { topstack::heap_delete(d); }
    Shape* e = j.p;
    if (!e) return;
    int a = e->area();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
