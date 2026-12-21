// V40: calls of templates inside templates with their arguments written out: a type
// parameter, a number type (an int widened to long long), a struct, an integer literal and
// the caller's own value parameter.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

namespace {
struct Pt { int x = 0; int y = 0; int sum() { return x + y; } };
}

template <class T>
static T twice(T v) { return v + v; }

template <class T>
static long long wide(T v) { return twice<long long>(v); }

template <class T, int N>
static T times(T v) { return v * N; }

template <class T, int M>
static T scaled(T v) { return times<T, M>(v) + times<T, 1>(twice<T>(v)); }

template <class T>
static int score(T& p) { int r = p.sum(); return r * 2; }

template <class T>
static int both(T& p) {
    int a = score<T>(p);
    int b = score<Pt>(p);
    return a + b;
}

void run(int n) {
    topstack::Scope s;
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; ++i) if (!b.push(i)) return;
    Pt p;
    p.x = n; p.y = 2;
    long long w = wide(n);
    int a = scaled<int, 4>(n);
    int c = both(p);
    std::printf("%lld %d %d\n", w, a, c);
}
