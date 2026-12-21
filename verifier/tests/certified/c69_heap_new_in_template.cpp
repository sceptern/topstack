#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

// V30: heap_new and heap_delete in function templates, with T a type parameter and with a
// fixed type.
template <class T> static T twice(T v) {
topstack::Scope s;
T* p = topstack::heap_new<T>(v);
T r = *p + *p;
topstack::heap_delete(p);
return r;
}

template <class T> static T plus_count(T v) {
topstack::Scope s;
int* c = topstack::heap_new<int>(3);
T r = v + *c;
return r;
}

void run(int n) {
topstack::GrowBuf<int> b;
int t = twice(n % 1000);
long long u = twice(static_cast<long long>(n));
int w = plus_count(t);
if (!b.push(t + w)) return;
std::printf("%d %lld\n", t, u);
}
