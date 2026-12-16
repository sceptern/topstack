#include <topstack/ref.hpp>
#include <topstack/slot_pool.hpp>
#include <topstack/stack.hpp>

// A reused slot is assigned a temporary; a self-relative link would not survive that.
struct Link {
    int v = 0;
    topstack::OptRef<Link> next;
};

void linked(int n) {
    topstack::SlotPool<Link> pool;
    Link* a = pool.make(Link{n, nullptr});
    if (!a) return;
}
