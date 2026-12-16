#include <cstddef>
#include <topstack/safe_ptr.hpp>
#include <topstack/slot_pool.hpp>

// V22: a SafePtr dereferenced only sometimes (the right operand of &&) would need its
// check to run only sometimes too: outside the subset.
void maybe(int v) {
    topstack::SlotPool<topstack::Tracked<int>> pool;
    auto a = pool.make_index(v);
    if (a == static_cast<std::size_t>(-1)) return;
    topstack::SafePtr<int> h(pool[a]);
    bool big = v > 3 && *h > 3;
    if (big) {
        pool.free_index(a);
    }
}
