#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V28: mutual recursion with heap_new in blocks, and make (from a Stack) in recursion.

static bool odd(int& acc, int n);

static bool even(int& acc, int n) {
if (n <= 0) return true;
if (n > 0) {
topstack::Scope s;
int* p = topstack::heap_new<int>(2 * n);
acc = acc + *p;
}
if (!odd(acc, n - 1)) return false;
return true;
}

static bool odd(int& acc, int n) {
if (n <= 0) return true;
if (n > 0) {
topstack::Scope s;
int* p = topstack::heap_new<int>(n);
acc = acc + *p;
}
if (!even(acc, n - 1)) return false;
return true;
}

static bool walk(int& acc, int n) {
if (n <= 0) return true;
if (n % 3 == 0) {
topstack::Scope s;
int* p = topstack::make<int>(n);
if (!p) return false;
acc = acc + *p;
}
if (!walk(acc, n - 1)) return false;
return true;
}

void run(int n) {
topstack::GrowBuf<int> b;
int t = 0;
if (!even(t, n % 40)) return;
if (!walk(t, n % 30)) return;
if (!b.push(t)) return;
}
