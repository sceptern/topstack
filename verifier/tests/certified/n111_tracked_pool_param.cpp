#include <cstddef>
#include <topstack/safe_ptr.hpp>
#include <topstack/slot_pool.hpp>

// V22: a pool of Tracked values passed to another function, which could free a slot
// behind the caller's SafePtrs: outside the subset.
static void drop(topstack::SlotPool<topstack::Tracked<int>>& pool, std::size_t at) {
    pool.free_index(at);
}

void handoff(int v) {
    topstack::SlotPool<topstack::Tracked<int>> pool;
    auto a = pool.make_index(v);
    if (a == static_cast<std::size_t>(-1)) return;
    topstack::SafePtr<int> h(pool[a]);
    drop(pool, a);
    int x = *h;
}
