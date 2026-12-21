// V41 (refused): a lambda held by a struct template captures by reference.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

namespace {
template <class F> struct Op {
    F f;
    int calls = 0;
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
    auto f = [&base](int x) { base = base + 1; return x * 2 + base; };
    Op<decltype(f)> op{f};
    op.call(3);
    op.call(n);
    int t = op.total;
    int c = op.calls;
    std::printf("%d %d\n", t, c);
}
