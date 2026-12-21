#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V50: heap_delete of a variable's address: refused, and the message says why.
void bad(int n) {
topstack::Scope s;
int x = n;
int* p = &x;
*p = *p + 1;
topstack::heap_delete(p);
}
