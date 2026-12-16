// V24: an explicit specialization of a certified struct template: Tally<int> would not be
// the checked pattern. Rejected (a trusted file rule).
#include <topstack/grow_buf.hpp>

namespace {
template <class T>
struct Tally {
    T total = 0;
    topstack::GrowBuf<T> seen;
    bool add(T v) {
        if (!seen.push(v)) return false;
        total = total + v;
        return true;
    }
    T get() {
        return total;
    }
};
template <>
struct Tally<int> {
    int total = 0;
    topstack::GrowBuf<int> seen;
    bool add(int v) { total = total + v; return true; }
    int get() { return total; }
};
}

void st_demo(int n) {
    Tally<int> a;
    for (int i = 0; i < n; i++) {
        if (!a.add(i)) return;
    }
    int r = a.get();
    if (r >= 0 && r < a.seen.size()) {
        a.seen[r] = 0;
    }
}
