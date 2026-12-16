#include <utility>
#include <topstack/grow_buf.hpp>

// A buffer named again after it was moved from.
void moved_then_used(int n) {
    topstack::GrowBuf<int> a;
    if (!a.push(n)) return;
    topstack::GrowBuf<int> b = std::move(a);
    if (!a.push(1)) return;
    if (!b.push(2)) return;
}
