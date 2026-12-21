#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V28: a recursive function may hold pointers (and the Scopes they come from) inside a
// block that makes no recursive call, and may call a helper that opens its own Scope.
struct P {
int x = 0;
int y = 0;
};

static bool score(int& r, int n) {
topstack::Scope s;
P* a = topstack::heap_new<P>(P{n, 3});
r = a->x * a->y;
return true;
}

static bool walk(int& acc, int n) {
if (n <= 0) return true;
if (n % 2 == 0) {
topstack::Scope s;
P* a = topstack::heap_new<P>(P{n, 2});
int* k = topstack::heap_new<int>(n);
acc = acc + a->x * a->y + *k;
}
for (int i = 0; i < 2; i++) {
topstack::Scope loop;
int* v = topstack::heap_new<int>(i);
acc = acc + *v;
}
int w = 0;
if (!score(w, n)) return false;
acc = acc + w;
if (n > 1) {
if (!score(w, n - 1)) return false;
if (!walk(acc, n - 2)) return false;
}
if (!walk(acc, n - 1)) return false;
return true;
}

void run(int n) {
topstack::GrowBuf<int> b;
int t = 0;
if (!walk(t, n % 12)) return;
if (!b.push(t)) return;
}
