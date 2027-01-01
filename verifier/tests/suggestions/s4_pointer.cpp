// V105: a pointer read through `*`, in a function that calls itself
#include <iostream>
#include <cstdlib>
#include <cmath>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
static int best(int* result, int x) {
    if (x > 3) { int y = best(result, x - 1); return y; }
    if (*result < x + 1) { *result = x + 1; }
    return x;
}
void topstack_main() {
    topstack::Scope scope;
    topstack::GrowBuf<int> b;
    if (!b.push(1)) std::abort();
    int* top = topstack::heap_new<int>(3);
    int r = best(top, 5);
    std::cout << r << "\n";
}
int main() { topstack_main(); return 0; }
