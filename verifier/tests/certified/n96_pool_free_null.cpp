#include <topstack/slot_pool.hpp>
#include <topstack/stack.hpp>

// free takes a pointer known not to be null.
void drop(int n) {
    topstack::SlotPool<int> pool;
    int* p = nullptr;
    if (n > 3) {
        int* q = pool.make(n);
        if (!q) return;
        p = q;
    }
    pool.free(p);
}
