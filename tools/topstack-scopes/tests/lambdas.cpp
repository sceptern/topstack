#include <topstack/fail.hpp>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <vector>
struct Node { int v; Node* next; };
static Node* G;
static std::function<void()> later;

long sum_list(const Node* n) { long s = 0; for (; n; n = n->next) s += n->v; return s; }

long lam_local() {                               // YES: the lambda only reads
    Node* n = topstack::make<Node>(1, nullptr);
    auto f = [&] { return n->v * 2; };
    return f();
}
Node* lam_out() {                                // NO: the lambda writes the node into `out`, returned
    Node* out = nullptr;
    auto f = [&] { out = topstack::make<Node>(2, nullptr); };
    f();
    return out;
}
long lam_global() {                              // NO: the lambda keeps it in a global
    auto f = [] { G = topstack::make<Node>(3, nullptr); };
    f();
    return G->v;
}
long lam_sort() {                                // YES: std::sort calls the comparator, which keeps nothing
    Node* a = topstack::make<Node>(5, nullptr);
    Node* b = topstack::make<Node>(4, a);
    std::vector<int> v{3, 1, 2};
    std::sort(v.begin(), v.end(), [&](int x, int y) { return x + a->v < y + b->v; });
    return v[0] + sum_list(b);
}
long lam_function() {                            // NO: the std::function is stored, then called; it keeps memory
    later = [] { G = topstack::make<Node>(6, nullptr); };
    later();
    return G->v;
}
void run_later() { later(); }
long calls_later() {                             // NO: run_later calls whatever `later` holds
    Node* n = topstack::make<Node>(7, nullptr);
    run_later();
    return n->v;
}
static int keep_cmp(const void* x, const void* y) {   // a comparator that keeps memory
    G = topstack::make<Node>(8, nullptr);
    return *(const int*)x - *(const int*)y;
}
long uses_qsort() {                              // NO: qsort calls keep_cmp
    int a[3] = {3, 1, 2};
    Node* n = topstack::make<Node>(9, nullptr);
    std::qsort(a, 3, sizeof(int), keep_cmp);
    return a[0] + n->v;
}
static void (*fp)() = nullptr;
static void keeper() { G = topstack::make<Node>(10, nullptr); }
long via_pointer() {                             // NO: a call through a pointer may reach keeper()
    fp = keeper;
    Node* n = topstack::make<Node>(11, nullptr);
    fp();
    return n->v;
}
struct Shape { virtual ~Shape() = default; virtual long area(int k) const { return k; } };
struct Keeper : Shape { long area(int k) const override { G = topstack::make<Node>(k, nullptr); return k; } };
struct Plain : Shape { long area(int k) const override { return 2 * k; } };
long virtual_keep(const Shape& s) {              // NO: Keeper::area keeps memory
    Node* n = topstack::make<Node>(12, nullptr);
    return s.area(n->v);
}
struct Tool { virtual ~Tool() = default; virtual long use(int k) const { return k + 1; } };
struct Hammer : Tool { long use(int k) const override { return k * 3; } };
long virtual_plain(const Tool& t) {              // YES: no override of use() keeps anything
    Node* n = topstack::make<Node>(13, nullptr);
    return t.use(n->v);
}
long catch_lambda(int x) {                       // NO: its lambda gets the Scope instead
    auto r = topstack::catch_from<int>([&] {     // YES: the lambda's body keeps nothing
        Node* n = topstack::make<Node>(x, nullptr);
        if (n->v < 0) topstack::fail(1);
        return n->v;
    });
    return r.failed ? -1 : r.value;
}
long lam_to_pointer() {                          // NO: the lambda becomes a function pointer that keeps memory
    long (*p)() = [] { G = topstack::make<Node>(14, nullptr); return 1L; };
    Node* n = topstack::make<Node>(15, nullptr);
    return p() + n->v;
}
struct Saver { Node* n; ~Saver() { G = n; } };
long dtor_keeps() {                              // NO: Saver's destructor keeps the node
    Saver s{topstack::make<Node>(16, nullptr)};
    return s.n->v;
}
struct Box { Node* n; };
long heap_box() {                                // NO: a heap object holding the node, kept in a global
    static Box* kept;
    Box* b = new Box{topstack::make<Node>(17, nullptr)};
    kept = b;
    return b->n->v;
}

int main() {
    Keeper k; Plain pl; Hammer h;
    long r[16]; int i = 0;
    r[i++] = lam_local(); r[i++] = lam_out()->v; r[i++] = lam_global(); r[i++] = lam_sort();
    r[i++] = lam_function(); r[i++] = calls_later(); r[i++] = uses_qsort(); r[i++] = via_pointer();
    r[i++] = virtual_keep(k) + virtual_keep(pl); r[i++] = virtual_plain(h); r[i++] = catch_lambda(4);
    r[i++] = lam_to_pointer(); r[i++] = dtor_keeps(); r[i++] = heap_box();
    for (int j = 0; j < i; j++) std::printf("%ld ", r[j]);
    std::printf("| G->v %d\n", G->v);
    std::printf("plain stack in use: %zu\n", topstack::plain_stack().used());
}
