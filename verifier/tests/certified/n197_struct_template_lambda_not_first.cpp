// V41 (refused): the lambda field is not the struct's first field, so the braces list more.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

namespace {
template <class F> struct Op {
    int calls = 0;
    F f;
    int total = 0;
    void call(int x) {
        calls = calls + 1;
        int r = f(x);
        total = total + r;
    }
};
}

void run(int n) {
    topstack::Scope s;
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; ++i) if (!b.push(i)) return;
    int base = n + 1;
    auto f = [base](int x) { return x * 2 + base; };
    Op<decltype(f)> op{0, f};
    op.call(3);
    op.call(n);
    int t = op.total;
    int c = op.calls;
    std::printf("%d %d\n", t, c);
}
