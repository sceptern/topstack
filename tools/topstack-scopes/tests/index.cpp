#include <topstack/stack.hpp>
#include <cstdint>
#include <cstdio>
struct alignas(16) INode { uint32_t l, r; int v; };   // every node on 16 bytes: n - o is exact
static uint32_t idx(INode* o, INode* n) { return uint32_t(n - o); }
uint32_t stored_idx(INode* o) {           // NO: the index is stored in a node, read back and returned
    INode* n = topstack::make<INode>(0u, 0u, 1);
    INode* m = topstack::make<INode>(idx(o, n), 0u, 2);
    return m->l;
}
long use_stored(INode* o) {               // YES: only data (v) comes out
    uint32_t i = stored_idx(o);
    return o[i].v;
}
struct Pair { uint32_t a; int b; };
uint32_t via_field(INode* o) {            // NO: an index goes through a field written later
    INode* n = topstack::make<INode>(0u, 0u, 3);
    Pair* p = topstack::make<Pair>(0u, 0);
    p->a = uint32_t(n - o);
    return p->a;
}
uint32_t via_array(INode* o) {            // NO: through an array element
    INode* n = topstack::make<INode>(0u, 0u, 4);
    uint32_t* arr = topstack::make_array<uint32_t>(4);
    arr[2] = uint32_t(n - o);
    return arr[2];
}
struct Ctor { uint32_t k; int w; Ctor(uint32_t kk, int ww) : k(kk), w(ww) {} };
uint32_t via_ctor(INode* o) {             // NO: through a constructor's member initializer
    INode* n = topstack::make<INode>(0u, 0u, 5);
    Ctor* c = topstack::make<Ctor>(uint32_t(n - o), 7);
    return c->k;
}
long data_only(INode* o) {                // YES: w and v are data, never indices
    Ctor* c = topstack::make<Ctor>(0u, 7);
    INode* n = topstack::make<INode>(0u, 0u, 1);
    return c->w + n->v + long(o != nullptr);
}
int main() {
    INode* o = topstack::make<INode>(0u, 0u, 0);
    long a = o[stored_idx(o)].v, b = use_stored(o), c = o[via_field(o)].v, d = o[via_array(o)].v;
    long e = o[via_ctor(o)].v, f = data_only(o);
    std::printf("%ld %ld %ld %ld %ld %ld\n", a, b, c, d, e, f);
    std::printf("plain stack in use: %zu\n", topstack::plain_stack().used());
}
