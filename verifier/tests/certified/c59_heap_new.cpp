#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V27: topstack::heap_new<T> inside a Scope. The innermost open Scope owns the object,
// and heap_new never returns null, so no `if (!p) return;` follows it.
struct P {
int x = 0;
int y = 0;
};

static int area(P* p) {
int r = 0;
if (p != nullptr) {
r = p->x * p->y;
}
return r;
}

void run(int n) {
topstack::Scope s;
P* a = topstack::heap_new<P>(P{3, 4});
int* k = topstack::heap_new<int>(n);
int t = area(a);
t = t + *k;
if (n > 0) {
topstack::Scope inner;
P* b = topstack::heap_new<P>(P{n, 2});
b->x = b->x + a->x;
int t2 = area(b);
t = t + t2;
}
for (int i = 0; i < 3; i++) {
topstack::Scope loop;
int* v = topstack::heap_new<int>(i);
t = t + *v;
}
*k = t;
}
