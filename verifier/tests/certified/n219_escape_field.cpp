#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct Holder {
topstack::Escape<int> e;
int k = 0;
};

void bad(int n) {
topstack::Scope outer;
int t = n + 1;
t = t * 2;
}
