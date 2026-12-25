// V78: a node in a GrowBuf links to one of a Scope: another stack, which a Ref16 does not reach.
#include <topstack/grow_buf.hpp>
#include <cstdio>
#include <cstdlib>
#include <topstack/ref16.hpp>
#include <topstack/stack.hpp>
struct T { int v = 0; topstack::OptRef16<T> l; topstack::OptRef16<T> r; };
void topstack_main() {
    topstack::Scope s;
    T* a = topstack::make<T>(1, nullptr, nullptr); if (!a) return;
    topstack::GrowBuf<T> b;
    T* c = b.push(2, a, nullptr); if (!c) return;
    T* d = c->l.get();
    if (d != nullptr) { int v = d->v; std::printf("%d\n", v); }
}
int main() { topstack_main(); return 0; }
