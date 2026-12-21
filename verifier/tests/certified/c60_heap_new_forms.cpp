#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V27: heap_new in a method, a bool helper, a range for, a while loop and nested Scopes,
// with the objects passed to helpers by pointer.
struct P {
int x = 0;
int y = 0;
};

namespace {
struct Counter {
int total = 0;
bool add(int n) {
topstack::Scope s;
int* p = topstack::heap_new<int>(n);
total = total + *p;
return true;
}
};
}

static bool merge(P* dst, P* src) {
if (dst != nullptr) {
if (src != nullptr) {
dst->x = dst->x + src->x;
}
}
return true;
}

static bool build(int n, int& out) {
topstack::Scope s;
P* a = topstack::heap_new<P>(P{n, 1});
if (!merge(a, a)) return false;
out = a->x + a->y;
return true;
}

void methods(int n) {
Counter c;
int m = n % 10;
for (int i = 0; i < m; i++) {
if (!c.add(i)) return;
}
int r = 0;
if (!build(n, r)) return;
}

void loops(int n) {
topstack::GrowBuf<int> b;
for (int i = 0; i < 10; i++) {
if (!b.push(i)) return;
}
int t = 0;
for (int v : b) {
topstack::Scope s;
int* p = topstack::heap_new<int>(v);
t = t + *p;
}
int k = n % 20;
while (k > 0) {
topstack::Scope s2;
int* q = topstack::heap_new<int>(k);
t = t + *q;
k = k - 1;
}
topstack::Scope outer;
P* a = topstack::heap_new<P>(P{t, 0});
int m = n % 5;
for (int i = 0; i < m; i++) {
topstack::Scope inner;
P* c = topstack::heap_new<P>(P{i, i});
if (!merge(a, c)) return;
}
}
