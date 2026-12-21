#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V30: make in a void function template.

template <class T> static void add(T& acc, T v) {
topstack::Scope s;
T* p = topstack::make<T>(v);
if (!p) return;
acc = acc + *p;
}

void run(int n) {
topstack::GrowBuf<int> b;
int t = 0;
add(t, n);
if (!b.push(t)) return;
std::printf("%d\n", t);
}
