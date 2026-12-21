#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
static int apply(int (*fp)(int), int x) { return fp(x) + 1; }
void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    auto twice = [](int x) { return x * 2; };
    int r = apply(twice, n);
    int s = apply([](int x) { return x - 3; }, n);
    std::printf("%d %d\n", r, s);
}
