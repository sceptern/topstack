#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V29: heap_new in a void helper, a value helper and a void method. heap_new never fails,
// so these functions need no failure path. Each Scope closes when its function returns.
namespace {
struct P {
int a = 0;
int b = 0;
};

}

static void bump(int& acc, int n) {
topstack::Scope s;
P* p = topstack::heap_new<P>(P{n, n + 1});
acc = acc + p->a + p->b;
}

static int sum_to(int n) {
topstack::Scope s;
int* t = topstack::heap_new<int>(0);
for (int i = 0; i < 10; i++) {
if (i < n) {
topstack::Scope each;
int* k = topstack::heap_new<int>(i);
*t = *t + *k;
}
}
int r = *t;
return r;
}

namespace {
struct Acc {
int total = 0;
void add(int n) {
topstack::Scope s;
int* q = topstack::heap_new<int>(n);
total = total + *q;
}
};
}

void run(int n) {
topstack::GrowBuf<int> buf;
int acc = 0;
bump(acc, n);
int t = sum_to(n);
Acc ac;
ac.add(t);
int out = acc + ac.total;
if (!buf.push(out)) return;
std::printf("%d\n", out);
}
