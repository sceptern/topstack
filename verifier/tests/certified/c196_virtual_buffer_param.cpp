// V91: a virtual function that fills a buffer; parameters without a name
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Sink { int n = 0; virtual int put(const int* q, topstack::GrowBuf<int>& out, int v) { if (!out.push(v)) std::abort(); if (q == nullptr) { return 0; } return *q; } };
struct Pair : Sink { int put(const int*, topstack::GrowBuf<int>& out, int v) override { if (!out.push(v)) std::abort(); if (!out.push(v)) std::abort(); n = n + 2; return n; } };
}
void topstack_main() {
    topstack::Scope s;
    topstack::GrowBuf<int> b; Pair* c = topstack::make<Pair>(); if (!c) return; Sink* p = c; int a = p->put(nullptr, b, 7); int m = static_cast<int>(b.size()); std::printf("%d %d\n", a, m);
}
int main() { topstack_main(); return 0; }
