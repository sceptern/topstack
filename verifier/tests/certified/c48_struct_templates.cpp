// V24: struct templates. An instance Ring<int, 8> is the pattern with its arguments in
// place; a struct may hold an instance, and a function may take one by reference.
#include <topstack/grow_buf.hpp>

namespace {
template <class T, int Cap>
struct Ring {
    topstack::GrowBuf<T> items;
    T last = 0;
    bool put(T v) {
        if (items.size() >= Cap) return true;
        if (!items.push(v)) return false;
        last = v;
        return true;
    }
    T sum() {
        T s = 0;
        for (T x : items) s = s + x;
        return s;
    }
    bool put2(T a, T b) {
        if (!put(a)) return false;
        if (!put(b)) return false;
        return true;
    }
};

struct Holder {
    Ring<long long, 4> r;
    int hits = 0;
};
}

static bool load(Ring<int, 8>& q, int n) {
    for (int i = 0; i < n; i++) {
        if (!q.put2(i, i + 1)) return false;
    }
    return true;
}

void ring_demo(int n) {
    Ring<int, 8> q;
    if (!load(q, n)) return;
    int s = q.sum();
    Holder h;
    if (!h.r.put(5)) return;
    long long t = h.r.sum();
    if (s >= 0 && s < q.items.size()) {
        q.items[s] = q.last;
    }
    if (t > 3) h.hits = 1;
}
