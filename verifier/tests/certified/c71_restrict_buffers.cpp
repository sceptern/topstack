#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V31: `__restrict` on GrowBuf reference parameters of a helper and a method: the checker
// already proves no other name reaches the buffer during the call.

static void add_bytes(topstack::GrowBuf<uint8_t>& __restrict a, topstack::GrowBuf<uint8_t>& __restrict b) {
    int m = static_cast<int>(a.size());
    if (static_cast<int>(b.size()) < m) m = static_cast<int>(b.size());
    for (int i = 0; i < m; i++) a[i] = static_cast<uint8_t>(a[i] + b[i]);
}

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
    topstack::GrowBuf<uint8_t> a;
    topstack::GrowBuf<uint8_t> b;
    for (int i = 0; i < 64; i++) {
        if (!a.push(static_cast<uint8_t>(i))) return;
        if (!b.push(static_cast<uint8_t>(n))) return;
    }
    add_bytes(a, b);
    Owner o;
    topstack::GrowBuf<int> x;
    if (!x.push(n)) return;
    if (!o.merge(x)) return;
}
