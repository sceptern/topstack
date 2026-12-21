// V44: a written value argument is the caller's value parameter plus a literal (M + 1).
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

template <class T, int N>
static T times(T v) { return v * N; }

template <class T, int M>
static T next(T v) { return times<T, M + 1>(v); }

void run(int n) {
    topstack::Scope s;
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    int r = next<int, 2>(n);
    std::printf("%d\n", r);
}
