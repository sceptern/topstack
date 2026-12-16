#include <topstack/grow_buf.hpp>

namespace {
struct Acc {
    int total = 0;
    topstack::GrowBuf<int> seen;
    bool add(int v) {
        if (!seen.push(v)) return false;
        total = total + v;
        return true;
    }
    int get() {
        return total;
    }
};
}

template <class T>
static bool feed(T& acc, int n) {
    for (int i = 0; i < n; i++) {
        if (!acc.add(i)) return false;
    }
    int r = acc.get();
    if (r > 100) acc.total = 100;
    return true;
}

void tm_demo(int n) {
    Acc a;
    if (!feed(a, n)) return;
    int r = a.get();
    if (r > 3) {
        a.total = 0;
    }
}
