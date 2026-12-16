#include <topstack/ref.hpp>
#include <topstack/slot_pool.hpp>

// V26: a pool of a struct with links (which a reused slot would not keep) is rejected,
// as a parameter as well as a local.
struct Link {
    int key = 0;
    topstack::OptRef<Link> next;
};

static bool add(topstack::SlotPool<Link>& pool, int k) {
    Link* l = pool.make(Link{k, nullptr});
    if (!l) return false;
    return true;
}

void links(int n) {
    topstack::SlotPool<Link> pool;
    for (int i = 0; i < n; i++) {
        if (!add(pool, i)) return;
    }
}
