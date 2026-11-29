// Goose's tree benchmark (bench/goose/tree.goose) on an arena (arena.h): Goose's
// idiomatic C++ version (tree.cpp, VARIANT 1) with `new` replaced by the arena and no
// teardown. Nodes are 24 bytes with 8-byte pointers; each is allocated before its
// children, as in tree.cpp.
#include "bench.h"
#include "arena.h"

#ifndef DEPTH
#define DEPTH BENCH_N
#endif

struct TNode { int32_t v; TNode* l; TNode* r; };

static TNode* build(int depth, uint64_t seed) {
    TNode* n = arena::make<TNode>((int32_t)xs_mod(seed, 1000), nullptr, nullptr);
    if (depth) { n->l = build(depth - 1, xs_next(seed)); n->r = build(depth - 1, xs_next(seed + 1)); }
    return n;
}
static long long sum_tree(const TNode* n, long long p) {
    long long s = n->v ^ p;
    if (n->l) s += sum_tree(n->l, p);
    if (n->r) s += sum_tree(n->r, p);
    return s;
}

int main() {
    arena::init();
    TNode* root = build(DEPTH, 12345);
    long long total = 0;
    for (long long p = 0; p < 8; p++) total += sum_tree(root, p);
    emit((1LL << (DEPTH + 1)) - 1);
    emit(total);
    return 0;
}
