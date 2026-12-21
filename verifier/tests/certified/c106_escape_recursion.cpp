#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

static int walk(int d) {
int r = 0;
if (d > 0) {
r = walk(d - 1);
}
if (d > 1) {
topstack::Scope outer;
int* keep = nullptr;
for (int i = 0; i < d; i++) {
topstack::Scope s;
topstack::Escape<int> v(i);
keep = v;
}
if (keep != nullptr) {
r = r + *keep;
}
}
return r;
}

void run(int n) {
topstack::Scope top;
int t = 0;
if (n > 0 && n < 50) {
t = walk(n);
}
t = t + 1;
}
