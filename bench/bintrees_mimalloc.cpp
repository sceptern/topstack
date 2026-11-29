// bintrees with mimalloc's heaps (mimalloc 2.1.2), its arena-style API: allocate into a
// heap, then mi_heap_destroy frees everything in it at once. Unlike a bump arena, a heap
// still sorts allocations into size-class pages with free lists.
//   VARIANT 0: a new heap per tree, mi_heap_malloc, mi_heap_destroy after the check.
//   VARIANT 1: the same with mi_heap_malloc_small, mimalloc's fast path for small sizes.
// The long-lived tree has its own heap for the whole run.
#include "bench.h"
#include <mimalloc.h>
#include <new>
#ifndef MAXDEPTH
#define MAXDEPTH BENCH_N
#endif
static const int MINDEPTH = 4;
struct Node { Node* l; Node* r; };
static Node* make(mi_heap_t* h, int d) {
#if VARIANT == 1
    void* p = mi_heap_malloc_small(h, sizeof(Node));
#else
    void* p = mi_heap_malloc(h, sizeof(Node));
#endif
    if (d == 0) return new (p) Node{nullptr, nullptr};
    Node* l = make(h, d - 1); Node* r = make(h, d - 1);
    return new (p) Node{l, r};
}
static long long check(const Node* n) { if (!n->l) return 1; return 1 + check(n->l) + check(n->r); }
static long long tree_check(int d) {
    mi_heap_t* h = mi_heap_new();
    long long c = check(make(h, d));
    mi_heap_destroy(h);
    return c;
}
int main() {
    emit(tree_check(MAXDEPTH + 1));
    mi_heap_t* longh = mi_heap_new();
    Node* lroot = make(longh, MAXDEPTH);
    for (int d = MINDEPTH; d <= MAXDEPTH; d += 2) {
        long long iters = 1LL << (MAXDEPTH - d + MINDEPTH), sum = 0;
        for (long long i = 0; i < iters; i++) sum += tree_check(d);
        emit(iters); emit(d); emit(sum);
    }
    emit(check(lroot));
}
