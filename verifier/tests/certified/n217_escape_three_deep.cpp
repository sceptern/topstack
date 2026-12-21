#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

void bad(int n) {
int* keep = nullptr;
if (n > 0) {
topstack::Scope a;
if (n > 1) {
topstack::Scope b;
if (n > 2) {
topstack::Scope c;
topstack::Escape<int> v(n);
keep = v;
}
}
if (keep != nullptr) {
*keep = 1;
}
}
}
