#include <topstack/slot_pool.hpp>

// V26: the same pool passed for two parameters: each must be a different pool (as for any
// two references a call passes).
static bool move_one(topstack::SlotPool<int>& from, topstack::SlotPool<int>& to) {
    int* a = from.make(1);
    if (!a) return false;
    int* b = to.make(*a);
    if (!b) return false;
    from.free(a);
    return true;
}

void twice(int n) {
    topstack::SlotPool<int> p;
    if (n > 0) {
        if (!move_one(p, p)) return;
    }
}
