#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V29: a helper's heap_new dies with the helper's Scope, so returning it is refused.
static int* grab(int n) {
topstack::Scope s;
int* p = topstack::heap_new<int>(n);
return p;
}

void run(int n) {
topstack::GrowBuf<int> b;
int* got = grab(n);
if (got != nullptr) {
if (!b.push(*got)) return;
}
}
