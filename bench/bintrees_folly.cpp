// bintrees with Folly's arena, folly::SysArena (Folly v2026.11.23.00): bump allocation
// in blocks it gets from malloc (4 KB by default), freed when the arena goes.
//   VARIANT 0: a new SysArena per tree (how it is usually used).
//   VARIANT 1: one SysArena for all the trees, clear()ed after each: it keeps its
//              blocks and starts over in the first one.
// The long-lived tree has its own arena for the whole run.
#include "bench.h"
#include <folly/memory/Arena.h>
#include <new>
#ifndef MAXDEPTH
#define MAXDEPTH BENCH_N
#endif
static const int MINDEPTH = 4;
struct Node { Node* l; Node* r; };
static Node* make(folly::SysArena& a, int d) {
    void* p = a.allocate(sizeof(Node));
    if (d == 0) return new (p) Node{nullptr, nullptr};
    Node* l = make(a, d - 1); Node* r = make(a, d - 1);
    return new (p) Node{l, r};
}
static long long check(const Node* n) { if (!n->l) return 1; return 1 + check(n->l) + check(n->r); }
#if VARIANT == 1
static folly::SysArena reused;
#endif
static long long tree_check(int d) {
#if VARIANT == 1
    long long c = check(make(reused, d));
    reused.clear();
    return c;
#else
    folly::SysArena a;
    return check(make(a, d));
#endif
}
int main() {
    emit(tree_check(MAXDEPTH + 1));
    folly::SysArena longa;
    Node* lroot = make(longa, MAXDEPTH);
    for (int d = MINDEPTH; d <= MAXDEPTH; d += 2) {
        long long iters = 1LL << (MAXDEPTH - d + MINDEPTH), sum = 0;
        for (long long i = 0; i < iters; i++) sum += tree_check(d);
        emit(iters); emit(d); emit(sum);
    }
    emit(check(lroot));
}
