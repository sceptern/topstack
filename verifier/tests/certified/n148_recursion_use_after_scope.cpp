#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V28: inside a recursive function, a pointer used after the Scope that owns its object
// has closed: Goose rejects it, as anywhere else.

static bool walk(int& acc, int n) {
if (n <= 0) return true;
if (n > 0) {
int* p = nullptr;
if (n > 1) {
topstack::Scope s;
int* q = topstack::heap_new<int>(n);
p = q;
}
if (p != nullptr) {
acc = acc + *p;
}
}
if (!walk(acc, n - 1)) return false;
return true;
}

void run(int n) {
topstack::GrowBuf<int> b;
int t = 0;
if (!walk(t, n % 40)) return;
if (!b.push(t)) return;
}
