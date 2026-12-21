// V45 (refused): a member specialization of a struct template.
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
template <class T, int K> T Acc<T, K>::scaled() { return total * K; }
template <> int Acc<int, 3>::scaled() { return 0; }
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
