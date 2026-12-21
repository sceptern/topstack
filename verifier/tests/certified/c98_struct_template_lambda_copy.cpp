// V44: copying an object of a struct template that holds a lambda (S<decltype(f)> c = a;) copies
// the lambda's captures with it.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
namespace {
template <class F> struct Counter {
    F step;
    long long sum = 0;
    void feed(int x) { sum = sum + step(x); }
};
}
void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    int lo = n;
    auto f = [lo](int x) -> long long { return x + lo; };
    Counter<decltype(f)> a{f};
    a.feed(1);
    Counter<decltype(f)> c = a;
    c.feed(2);
    long long x = a.sum;
    long long y = c.sum;
    std::printf("%lld %lld\n", x, y);
}
