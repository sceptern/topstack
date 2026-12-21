#include <cstdio>
#include <topstack/grow_buf.hpp>
struct Op { int (*f)(int); int base; };
void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    Op o{[](int x) { return x * 2; }, 3};
    std::printf("%d\n", o.f(n) + o.base);
}

