// V93: an index that a constructor stored
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n; A(int v) : n(v) {} virtual int f() const { return n; } };
}
void topstack_main() {
    topstack::Scope s;
    topstack::GrowBuf<int> b; if (!b.push(1)) return; A* c = topstack::make<A>(9000); if (!c) return; int i = c->f(); int a = b[i];
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
