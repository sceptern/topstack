// V78: a node of the outer Scope links to one of an inner Scope, which is gone when the link is followed.
#include <cstdio>
#include <cstdlib>
#include <topstack/ref16.hpp>
#include <topstack/stack.hpp>
struct T { int v = 0; topstack::OptRef16<T> l; topstack::OptRef16<T> r; };
void topstack_main() {
    topstack::Scope s;
    T* a = topstack::make<T>(1, nullptr, nullptr); if (!a) return;
    for (int i = 0; i < 1; i++) { topstack::Scope in; T* b = topstack::make<T>(2, nullptr, nullptr); if (!b) return; a->l = b; }
    T* c = a->l.get();
    if (c != nullptr) { int v = c->v; std::printf("%d\n", v); }
}
int main() { topstack_main(); return 0; }
