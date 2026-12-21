#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

void bad(int n) {
int* p = nullptr;
topstack::Scope outer;
if (n > 0) {
topstack::Scope s;
int* q = topstack::heap_new<int>(1);
p = q;
}
if (p != nullptr) {
*p = 3;
}
}
