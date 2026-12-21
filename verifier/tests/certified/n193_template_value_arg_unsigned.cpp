// V44 (refused): a written value argument M + 1 with M unsigned, which C++ computes with wraparound.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

template <class T, int N>
static T times(T v) { return v * N; }

template <class T, unsigned M>
static T next(T v) { return times<T, M + 1>(v); }

void run(int n) {
    topstack::Scope s;
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    int r = next<int, 2u>(n);
    std::printf("%d\n", r);
}
