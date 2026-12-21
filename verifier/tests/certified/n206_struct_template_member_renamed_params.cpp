// V45 (refused): a member defined outside with renamed template parameters.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

namespace {
template <class T, int K> struct Acc {
    T total{};
    int calls = 0;
    void add(T x);
    T scaled();
};
template <class T, int K> void Acc<T, K>::add(T x) {
    total = total + x;
    calls = calls + 1;
}
template <class U, int K> U Acc<U, K>::scaled() { return total * K; }
}

void run(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; ++i) if (!b.push(i)) return;
    Acc<int, 3> a;
    a.add(n);
    a.add(4);
    int s = a.scaled();
    int c = a.calls;
    std::printf("%d %d\n", s, c);
}
