#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

void bad(int n) {
topstack::Scope s;
topstack::Escape<int> v(n);
*v = *v + 1;
}
