#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

void run(int n) {
topstack::Scope s;
auto f = [](int v) {
int* p = topstack::heap_new<int>(v);
return *p;
};
int t = f(n);
}
