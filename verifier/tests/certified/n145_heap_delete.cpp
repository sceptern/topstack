#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

void bad(int n) {
topstack::Scope s;
int* p = topstack::heap_new<int>(n);
topstack::heap_delete(p);
*p = 3;
}
