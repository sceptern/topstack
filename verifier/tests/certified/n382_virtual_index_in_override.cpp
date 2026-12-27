// V91: one override reads out of range
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Get { int at = 0; virtual int from(topstack::GrowBuf<int>& b) const { return 0; } };
struct Any : Get { int from(topstack::GrowBuf<int>& b) const override { int i = at; int x = b[i]; return x; } };
}
void topstack_main() {
    topstack::Scope s;
    topstack::GrowBuf<int> b; if (!b.push(1)) return; Any* c = topstack::make<Any>(); if (!c) return; c->at = 9000; const Get* p = c; int a = p->from(b);
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
