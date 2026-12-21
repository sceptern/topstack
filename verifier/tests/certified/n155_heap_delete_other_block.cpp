#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V30: the delete is in another block (an if), and p is used after it.

namespace {
struct P {
int a = 0;
int b = 0;
};
}
static int f(int n) {
topstack::Scope s;
int* p = topstack::heap_new<int>(n);
if (n > 3) {
topstack::heap_delete(p);
}
int r = *p;
return r;
}

void run(int n) {
topstack::GrowBuf<int> buf;
int out = f(n);
if (!buf.push(out)) return;
std::printf("%d\n", out);
}
