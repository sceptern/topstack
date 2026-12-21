#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

struct P {
int x = 0;
int y = 0;
};

void run(int n) {
int keep = 0;
topstack::Scope outer;
for (int i = 0; i < 4; i++) {
topstack::Scope s;
topstack::Escape<P> a(P{i, n});
a->y = a->y + a->x;
keep = keep + a->y;
topstack::heap_delete(a);
}
keep = keep + 1;
}
