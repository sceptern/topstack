#include <cstdio>
#include <topstack/grow_buf.hpp>
template <class F> static int apply(F f, int x) { return f(x) + 1; }
void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    auto twice = [](int x) { return x * 2; };
    int r = apply(twice, n);
    int k = 4;
    auto addk = [k](int x) { return x + k; };
    int s = apply(addk, n);
    std::printf("%d %d\n", r, s);
}

