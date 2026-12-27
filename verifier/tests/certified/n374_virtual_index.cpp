// V91: one override returns an index that is out of range
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
// UNSAFE: one override returns an index that is out of range. Must be refused.
namespace {
struct Pick { int id = 0; virtual int at() const { return 0; } };
struct Far : Pick { int at() const override { return 7; } };
}
void topstack_main() {
    topstack::Scope s;
    topstack::GrowBuf<int> buf; if (!buf.push(1)) { return; }
    Far* f = topstack::make<Far>(); if (!f) return;
    const Pick* p = f;
    int i = p->at();
    int x = buf[i];
    std::printf("%d\n", x);
}
int main() { topstack_main(); return 0; }
