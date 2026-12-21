#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

void bad(int n) {
topstack::Scope outer;
int* keep = nullptr;
for (int i = 0; i < n; i++) {
topstack::Scope each;
int* q = topstack::heap_new<int>(i);
keep = q;
}
if (keep != nullptr) {
*keep = 1;
}
}
