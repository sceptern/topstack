// V44 (refused): a call inside a template writes its first template argument and leaves the
// rest to deduction, but the remaining parameter has a default.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

template <class A, class B = long>
static A first(A a, B b) { return a + static_cast<A>(b); }

template <class T>
static T pick(T v) {
    int k = 2;
    return first<T>(v, k);
}

void run(int n) {
    topstack::Scope s;
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    int r = pick(n);
    std::printf("%d\n", r);
}
