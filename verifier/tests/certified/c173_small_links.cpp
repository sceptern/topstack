// V78: nodes that link with OptRef16, made by a recursive function with their links set, and a link tested against null.
#include <cstdio>
#include <cstdlib>
#include <topstack/ref16.hpp>
#include <topstack/stack.hpp>
struct T { int v = 0; topstack::OptRef16<T> l; topstack::OptRef16<T> r; };
static T* build(int lo, int hi) {
    if (lo > hi) return nullptr;
    int m = lo + (hi - lo) / 2;
    T* a = build(lo, m - 1);
    T* b = build(m + 1, hi);
    T* n = topstack::make<T>(m, a, b);
    if (!n) std::abort();
    return n;
}
static int leaves(T* t) {
    if (t == nullptr) return 0;
    if (!(t->l != nullptr) && !(t->r != nullptr)) return 1;
    T* a = t->l.get();
    int x = leaves(a);
    T* b = t->r.get();
    int y = leaves(b);
    return x + y;
}
static T* insert(T* t, int k) {
    if (t == nullptr) { T* n = topstack::make<T>(k, nullptr, nullptr); if (!n) std::abort(); return n; }
    if (k < t->v) { T* a = t->l.get(); T* x = insert(a, k); t->l = x; }
    else { T* b = t->r.get(); T* y = insert(b, k); t->r = y; }
    return t;
}
void topstack_main() {
    topstack::Scope s;
    T* t = build(1, 20);
    t = insert(t, 33);
    int n = leaves(t);
    std::printf("%d\n", n);
}
int main() { topstack_main(); return 0; }
