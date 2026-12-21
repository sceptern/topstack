#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V30: make in a void lambda: if it fails the lambda returns and its caller goes on.

void run(int n) {
topstack::GrowBuf<int> b;
int acc = 0;
auto put = [&](int v) {
topstack::Scope s;
int* p = topstack::make<int>(v);
if (!p) return;
acc = acc + *p;
};
put(n);
put(n + 1);
if (!b.push(acc)) return;
std::printf("%d\n", acc);
}
