#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V31: a struct passing its own buffer field to its `__restrict` method parameter is refused.

namespace {
struct Owner {
    topstack::GrowBuf<int> items;
    bool merge(topstack::GrowBuf<int>& __restrict other) {
        int m = static_cast<int>(other.size());
        for (int i = 0; i < m; i++) { if (!items.push(other[i])) return false; }
        return true;
    }
};
}

void run(int n) {
    Owner o;
    if (!o.items.push(n)) return;
    if (!o.merge(o.items)) return;
}
