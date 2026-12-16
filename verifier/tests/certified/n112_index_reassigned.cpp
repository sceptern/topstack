#include <cstddef>
#include <topstack/slot_pool.hpp>

// V22: a make_index result names its slot for good; assigning it another value is
// outside the subset.
void moved(int v) {
    topstack::SlotPool<int> pool;
    auto a = pool.make_index(v);
    if (a == static_cast<std::size_t>(-1)) return;
    auto b = pool.make_index(v + 1);
    if (b == static_cast<std::size_t>(-1)) return;
    a = b;
    int x = pool[a];
}
