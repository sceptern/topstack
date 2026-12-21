#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

void run(int n) {
int* last = nullptr;
int* prev = nullptr;
topstack::Scope outer;
int* base = topstack::heap_new<int>(n);
for (int i = 0; i < 8; i++) {
topstack::Scope s;
topstack::Escape<int> v(i);
prev = last;
last = v;
if (prev != nullptr) {
*v = *v + *prev;
}
}
if (last != nullptr) {
*base = *base + *last;
}
}
