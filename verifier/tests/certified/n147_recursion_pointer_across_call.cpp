#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V28: a pointer in a block that also makes the recursive call is live across it: refused.

static bool walk(int& acc, int n) {
if (n > 0) {
topstack::Scope s;
int* p = topstack::heap_new<int>(n);
if (!walk(acc, n - 1)) return false;
acc = acc + *p;
}
return true;
}

void run(int n) {
topstack::GrowBuf<int> b;
int t = 0;
if (!walk(t, n % 40)) return;
if (!b.push(t)) return;
}
