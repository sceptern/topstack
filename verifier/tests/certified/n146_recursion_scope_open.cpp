#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V28: a Scope and its pointer at the top of a recursive function stay open across the
// recursive call: refused (a recursive call keeps only the caller's plain values).

static bool walk(int& acc, int n) {
if (n <= 0) return true;
topstack::Scope s;
int* p = topstack::heap_new<int>(n);
acc = acc + *p;
if (!walk(acc, n - 1)) return false;
return true;
}

void run(int n) {
topstack::GrowBuf<int> b;
int t = 0;
if (!walk(t, n % 40)) return;
if (!b.push(t)) return;
}
