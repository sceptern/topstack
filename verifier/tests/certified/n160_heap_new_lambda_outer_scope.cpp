#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V30: heap_new in a lambda names the caller's Scope, not one opened in the lambda.

void run(int n) {
topstack::GrowBuf<int> b;
topstack::Scope s;
int acc = 0;
auto put = [&](int v) {
int* p = topstack::heap_new<int>(v);
acc = acc + *p;
};
put(n);
if (!b.push(acc)) return;
std::printf("%d\n", acc);
}
