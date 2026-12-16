#include <topstack/grow_buf.hpp>
#include <cstdio>

static int dbl(int x) { return x * 2; }
static int inc(int x) { return x + 1; }
static int neg(int x) { return 0 - x; }

namespace {
struct Op {
    int (*f)(int) = &inc;
    int k = 1;
    int run(int x) {
        return f(x) + k;
    }
};
}

static int apply(int (*f)(int), int x) {
    return f(x);
}

static int twice(int (*f)(int), int x) {
    int y = apply(f, x);
    return apply(f, y);
}

void fp_demo(int n, int pick) {
    topstack::GrowBuf<int> b;
    Op op;
    if (pick > 0) {
        op.f = &dbl;
    }
    int (*g)(int) = &neg;
    for (int i = 0; i < n; i++) {
        int r = op.run(i);
        int v = twice(dbl, i) + apply(g, i) + r + op.f(i);
        if (!b.push(v)) return;
    }
    g = op.f;
    int last = apply(g, n);
    if (n > 0 && n - 1 < b.size()) {
        last = last + b[n - 1];
    }
    std::printf("%d\n", last);
}
