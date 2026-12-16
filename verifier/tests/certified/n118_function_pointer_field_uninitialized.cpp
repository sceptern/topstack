#include <topstack/grow_buf.hpp>

static int dbl(int x) { return x * 2; }

// A function pointer field names a function from the start.
namespace {
struct Op {
    int (*f)(int);
    int k = 1;
};
}

void run(int n) {
    topstack::GrowBuf<int> b;
    Op op;
    op.f = &dbl;
    if (!b.push(op.f(n))) return;
}
