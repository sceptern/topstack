#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V30: heap_new and heap_delete in a range loop's body, under a Scope opened there.
void run(int n) {
topstack::GrowBuf<int> b;
if (!b.push(n)) return;
if (!b.push(n + 1)) return;
int acc = 0;
for (int x : b) {
topstack::Scope s;
int* p = topstack::heap_new<int>(x);
acc = acc + *p;
topstack::heap_delete(p);
}
std::printf("%d\n", acc);
}
