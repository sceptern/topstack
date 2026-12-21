#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V30: a Scope opened between heap_new and heap_delete is still open at the delete.

namespace {
struct P {
int a = 0;
int b = 0;
};
}
static int f(int n) {
topstack::Scope s;
int* p = topstack::heap_new<int>(n);
topstack::Scope t;
int* q = topstack::heap_new<int>(n);
*q = *p;
topstack::heap_delete(p);
int r = *q;
return r;
}

void run(int n) {
topstack::GrowBuf<int> buf;
int out = f(n);
if (!buf.push(out)) return;
std::printf("%d\n", out);
}
