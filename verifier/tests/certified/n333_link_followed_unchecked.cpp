// V78: a link that may be null is followed without a test.
#include <cstdio>
#include <cstdlib>
#include <topstack/ref16.hpp>
#include <topstack/stack.hpp>
struct T { int v = 0; topstack::OptRef16<T> l; topstack::OptRef16<T> r; };
void topstack_main() {
    topstack::Scope s;
    T* a = topstack::make<T>(1, nullptr, nullptr); if (!a) return;
    if (!(a->l != nullptr)) { T* c = a->l.get(); int v = c->v; std::printf("%d\n", v); }
}
int main() { topstack_main(); return 0; }
