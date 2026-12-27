// V91: virtual functions and parallel calls in one file
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/parallel.hpp>
namespace {
struct Shape { int id = 0; virtual int area(int k) { return k; }  };
struct Circle : Shape { int r = 0; int area(int k) override { id = id + 1; return id; } };
}
void topstack_main() { topstack::Scope s; Circle* c = topstack::make<Circle>(); if (!c) return; Shape* p = c; topstack::GrowBuf<int> v; for (int i = 0; i < 100; ++i) { if (!v.push(0)) return; } topstack::parallel_for(v, [&](std::size_t i, int& x) { x = p->area(1); }); int a = v[0]; std::printf("%d\n", a); }
int main() { topstack_main(); return 0; }
