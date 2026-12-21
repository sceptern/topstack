#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

static int get(topstack::Escape<int> v) {
return *v;
}

void bad(int n) {
topstack::Scope outer;
if (n > 0) {
topstack::Scope s;
topstack::Escape<int> v(n);
int t = get(v);
*v = t;
}
}
