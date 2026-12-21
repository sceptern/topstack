#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V30: heap_delete of a struct with a destructor (only scalars and plain structs).

namespace {
struct C {
int a = 0;
~C() { a = 0; }
};
}

static int f(int n) {
topstack::Scope s;
C* p = topstack::heap_new<C>(C{n});
int r = p->a;
topstack::heap_delete(p);
return r;
}

void run(int n) {
topstack::GrowBuf<int> buf;
int out = f(n);
if (!buf.push(out)) return;
std::printf("%d\n", out);
}
