#include <topstack/grow_buf.hpp>

static int dbl(int x) { return x * 2; }
static int add(int x, int y) { return x + y; }

// A call through a field `o.f` is dispatched by the field's signature, found by its
// name: two structs with a field `f` of different signatures are not told apart.
namespace {
struct One { int (*f)(int) = &dbl; };
struct Two { int (*f)(int, int) = &add; };
}

void run(int n) {
    topstack::GrowBuf<int> b;
    One a;
    Two c;
    int x = a.f(n);
    int y = c.f(n, 1);
    if (!b.push(x + y)) return;
}
