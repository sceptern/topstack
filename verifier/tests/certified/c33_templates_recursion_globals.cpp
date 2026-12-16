#include <cstdio>
#include <topstack/grow_buf.hpp>

// V21: function templates, recursion inside expressions, globals.
static const int LIMIT = 40;
constexpr int SCALE = 3;
static int calls = 0;

template <class T> static T larger(T a, T b) {
    if (a < b) return b;
    return a;
}
template <int N> static int add_n(int x) { return x + N; }
template <typename T> static T clamp_to(T v, T lo, T hi) {
    T r = v;
    if (r < lo) r = lo;
    if (r > hi) r = hi;
    return r;
}

static int fib(int n) {
    if (n < 2) return n;
    return fib(n - 1) + fib(n - 2);
}
static int depth(int n, int& seen) {
    if (n <= 0) return 0;
    seen = seen + 1;
    return depth(n - 1, seen) + 1;
}
static void count_call() { calls = calls + 1; }

void templates(int a, int b) {
    int m = larger(a, b);
    long long w = larger<long long>(static_cast<long long>(a), 7ll);
    int z = add_n<SCALE>(m);
    topstack::GrowBuf<int> xs;
    int n = a % LIMIT;
    if (n < 0) n = 0;
    for (int i = 0; i < n; i++) {
        if (!xs.push(clamp_to(z + i, 0, 100))) return;
    }
    int f = fib(n % 20);
    int seen = 0;
    int d = depth(n, seen);
    count_call();
    int c = calls;
    std::printf("%d %lld %d %d %d %d %d\n", m, w, z, f, d, seen, c);
}
