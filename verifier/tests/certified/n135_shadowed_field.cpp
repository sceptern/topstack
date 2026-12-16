#include <topstack/grow_buf.hpp>

// V26: a derived struct's fields have names of their own: C++ would keep two `count`s,
// one hidden.
namespace {
struct Base {
    int count = 0;
    topstack::GrowBuf<int> xs;
};
struct Derived : Base {
    int count = 5;
};
}

void run(int n) {
    Derived d;
    if (!d.xs.push(n)) return;
    d.count = d.count + 1;
}
