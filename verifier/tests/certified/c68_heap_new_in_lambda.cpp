#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V30: heap_new in a lambda, under a Scope opened inside it (it closes when the lambda
// returns), and a heap_delete there.
void run(int n) {
topstack::GrowBuf<int> b;
int acc = 0;
auto put = [&](int v) {
topstack::Scope s;
int* p = topstack::heap_new<int>(v);
acc = acc + *p;
topstack::heap_delete(p);
int* q = topstack::heap_new<int>(acc);
acc = *q + 1;
};
put(n);
put(n + 2);
if (!b.push(acc)) return;
std::printf("%d\n", acc);
}
