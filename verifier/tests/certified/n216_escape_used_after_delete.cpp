#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

void bad(int n) {
topstack::Scope outer;
if (n > 0) {
topstack::Scope s;
topstack::Escape<int> v(n);
topstack::heap_delete(v);
*v = 1;
}
}
