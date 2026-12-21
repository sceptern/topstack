#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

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

void good(int n) {
int* p = nullptr;
P* keep = nullptr;
topstack::Scope outer;
if (n > 0) {
topstack::Scope s;
topstack::Escape<int> q(1);
*q = *q + n;
p = q;
topstack::Escape<P> b(P{n, 2});
b->x = b->x + 1;
int t = area(b);
*q = *q + t;
keep = b;
}
if (p != nullptr) {
*p = 3;
}
int u = area(keep);
if (p != nullptr) {
*p = *p + u;
}
}
