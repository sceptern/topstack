#include <cstddef>
#include <cstdio>
#include <topstack/safe_ptr.hpp>
#include <topstack/slot_pool.hpp>

// V22: generation-checked handles. A SafePtr into a pool of Tracked values goes stale
// when its slot is freed or reused; alive() says so, and using a stale one is TopStack's
// rule_violation (a stop), never a read of the wrong value. make_index gives slot numbers.
void replacement_value(int input) {
    topstack::SlotPool<topstack::Tracked<int>> pool;
    auto first = pool.make_index(input);
    if (first == static_cast<std::size_t>(-1)) return;
    topstack::SafePtr<int> previous(pool[first]);
    auto spare = pool.make_index(25);
    if (spare == static_cast<std::size_t>(-1)) return;
    topstack::SafePtr<int> keep(pool[spare]);
    pool.free_index(first);
    auto next = pool.make_index(17);
    if (next == static_cast<std::size_t>(-1)) return;
    topstack::SafePtr<int> current(pool[next]);
    int kept = *keep;
    *current = kept + 1;
    bool old = previous.alive();
    bool now = current.alive();
    int result = *current;
    pool.free_index(spare);
    bool kept_alive = keep.alive();
    std::printf("replacement_value: %d %d %d %d\n", result, old ? 1 : 0, now ? 1 : 0, kept_alive ? 1 : 0);
}

void tracked_slots(int n) {
    topstack::SlotPool<topstack::Tracked<int>> pool;
    int total = 0;
    for (int i = 0; i < n; i++) {
        auto at = pool.make_index(i);
        if (at == static_cast<std::size_t>(-1)) return;
        topstack::SafePtr<int> h(pool[at]);
        *pool[at] = *pool[at] + 10;
        if (h.alive()) {
            total = total + *h;
        }
        if (i % 2 == 0) {
            pool.free_index(at);
            int cleared = *pool[at];
            total = total + cleared;
        }
    }
    std::printf("tracked_slots: %d\n", total);
}

void raw_pool_value(int value) {
    topstack::SlotPool<int> slots;
    auto first = slots.make_index(value);
    if (first == static_cast<std::size_t>(-1)) return;
    auto second = slots.make_index(0);
    if (second == static_cast<std::size_t>(-1)) return;
    int saved = slots[first];
    slots[second] = saved;
    slots.free_index(first);
    int out = slots[second];
    std::printf("raw_pool_value: %d\n", out);
}

int main() {
    replacement_value(5);
    tracked_slots(6);
    raw_pool_value(42);
    return 0;
}
