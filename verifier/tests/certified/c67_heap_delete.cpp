#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V30: heap_delete before the Scope ends, on a pointer made in the same block and used
// only through *p and p->f until then; its slot is reused by the next heap_new.
namespace {
struct P {
int a = 0;
int b = 0;
};
}

static int pair_sum(int n) {
topstack::Scope s;
P* p = topstack::heap_new<P>(P{n, n + 1});
p->a = p->a + 2;
int v = p->a + p->b;
topstack::heap_delete(p);
int* q = topstack::heap_new<int>(v);
int r = *q;
return r;
}

static int loop_sum(int n) {
topstack::Scope s;
int* t = topstack::heap_new<int>(0);
for (int i = 0; i < 10; i++) {
int* k = topstack::heap_new<int>(i + n);
*t = *t + *k;
topstack::heap_delete(k);
}
int r = *t;
return r;
}

void run(int n) {
topstack::GrowBuf<int> buf;
int out = pair_sum(n) + loop_sum(n % 100);
if (!buf.push(out)) return;
std::printf("%d\n", out);
}
