// V76: a root may stop with std::abort() too; its own `return;` is then an ordinary early end.
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
struct N { int v = 0; N* next = nullptr; };
static N* find(N* n, int v) {
    while (n != nullptr) { if (n->v == v) { return n; } n = n->next; }
    return nullptr;
}
void topstack_main(int k) {
    topstack::Scope s;
    topstack::GrowBuf<int> b;
    if (!b.push(k)) std::abort();
    if (k > 7) { std::printf("big\n"); return; }
    N* a = topstack::heap_new<N>(N{1, nullptr});
    N* c = topstack::heap_new<N>(N{2, a});
    N* f = find(c, 1);
    if (f == nullptr) std::abort();
    int x = f->v;
    f->v = 5;
    int y = b[0];
    std::printf("%d %d\n", x, y);
}
int main(int argc, char**) { topstack_main(argc); }
