#include <topstack/grow_buf.hpp>

static int dbl(int x) { return x * 2; }
static int apply(int (*f)(int), int x) { return f(x); }

// A function pointer is never null: every value is a function of the file.
void run(int n) {
    topstack::GrowBuf<int> b;
    int a = apply(&dbl, n);
    int c = apply(nullptr, n);
    if (!b.push(a + c)) return;
}
