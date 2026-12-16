#include <topstack/grow_buf.hpp>

static auto counter(int start) {
    return [start]() mutable -> int {
        start = start + 1;
        return start;
    };
}

void lam_demo(int n, int base) {
    topstack::GrowBuf<int> b;
    int seen = 0;
    auto next = [base, &seen](int step) mutable -> int {
        base = base + step;
        seen = seen + 1;
        return base;
    };
    auto add = [base](int x) -> int { return x + base; };
    auto add2 = add;
    auto c = counter(base);
    for (int i = 0; i < n; i++) {
        int v = next(i);
        int w = c();
        int u = add2(v);
        if (!b.push(v + w + u)) return;
    }
    int last = 0;
    if (n > 0 && n - 1 < b.size()) {
        last = b[n - 1] + seen;
    }
    b.clear();
}
