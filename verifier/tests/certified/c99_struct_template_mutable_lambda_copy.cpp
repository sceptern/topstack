// V44: copying an object that holds a mutable lambda: the copy starts from the lambda's state at
// the copy, and the two then count on their own.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
namespace {
template <class F> struct Ticker {
    F next;
    long long last = 0;
    void tick() { last = next(); }
};
}
void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    long long count = n;
    auto f = [count]() mutable -> long long { count = count + 1; return count; };
    Ticker<decltype(f)> a{f};
    a.tick();
    a.tick();
    Ticker<decltype(f)> c = a;
    c.tick();
    a.tick();
    c.tick();
    long long x = a.last;
    long long y = c.last;
    std::printf("%lld %lld\n", x, y);
}
