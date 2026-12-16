#include <topstack/grow_buf.hpp>

// A template body's x.m() on a T value is one call for every struct T stands for: their
// methods m have the same parameters and result.
namespace {
struct A {
    int total = 0;
    bool add(int v) { total = total + v; return true; }
};
struct B {
    long long total = 0;
    bool add(long long v) { total = total + v; return true; }
};
}

template <class T>
static bool feed(T& acc, int n) {
    if (!acc.add(n)) return false;
    return true;
}

void run(int n) {
    topstack::GrowBuf<int> b;
    A a;
    B c;
    if (!feed(a, n)) return;
    if (!feed(c, n)) return;
    if (!b.push(a.total)) return;
}
