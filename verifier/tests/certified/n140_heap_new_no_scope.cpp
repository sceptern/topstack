#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

void run(int n) {
int* p = topstack::heap_new<int>(n);
*p = 1;
}
