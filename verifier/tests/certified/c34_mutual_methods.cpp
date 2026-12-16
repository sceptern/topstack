#include <cstdio>
#include <topstack/grow_buf.hpp>

// V21: two methods calling each other on this (a recursive-descent walk over a buffer).
namespace {
struct Walker {
    int depth = 0;
    int leaves = 0;
    bool even(topstack::GrowBuf<int>& b, int i) {
        if (i <= 0) {
            leaves = leaves + 1;
            return true;
        }
        depth = depth + 1;
        bool r = odd(b, i - 1);
        return r;
    }
    bool odd(topstack::GrowBuf<int>& b, int i) {
        if (i <= 0) return false;
        if (i < b.size()) {
            leaves = leaves + b[i] % 2;
        }
        bool r = even(b, i - 1);
        return r;
    }
};
}

void walk(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < 20; i++) {
        if (!b.push(i * 7)) return;
    }
    Walker w;
    int k = n % 30;
    if (k < 0) k = 0;
    bool e = w.even(b, k);
    int d = w.depth;
    int l = w.leaves;
    int ev = 0;
    if (e) ev = 1;
    std::printf("%d %d %d\n", ev, d, l);
}
