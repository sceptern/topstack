// Goose's interp benchmark (bench/goose/interp.goose) on an arena (arena.h): the same
// tagged nodes and switch as interp_topstack.cpp, each only as big as its kind needs,
// but with 8-byte pointers: a number 8 bytes, a negation 16, an add or multiply 24.
// Children are made before their parent, as in Goose's C++ and topstack versions.
#include "bench.h"
#include "arena.h"

#ifndef DEPTH
#define DEPTH BENCH_N
#endif
static const long long M = 1000003;

struct Expr { uint8_t tag; };                                     // 0 num, 1 add, 2 mul, 3 neg
struct Num : Expr { int32_t v; };
struct Bin : Expr { Expr* l; Expr* r; };
struct Neg : Expr { Expr* of; };

static long long count = 0;

static Expr* build(int depth, uint64_t seed) {
    uint64_t r = xs_next(seed);
    count++;
    if (depth == 0) return arena::make<Num>(Expr{0}, (int32_t)xs_mod(r, 1000));
    uint64_t k = xs_mod(r, 8);
    if (k < 1) {
        Expr* a = build(depth - 1, r);
        return arena::make<Neg>(Expr{3}, a);
    }
    Expr* a = build(depth - 1, r);
    Expr* b = build(depth - 1, xs_next(r));
    return arena::make<Bin>(Expr{uint8_t(k < 5 ? 1 : 2)}, a, b);
}

static long long eval(const Expr* e, long long p) {
    switch (e->tag) {
        case 0: return (static_cast<const Num*>(e)->v + p) % M;
        case 1: { auto* b = static_cast<const Bin*>(e); return (eval(b->l, p) + eval(b->r, p)) % M; }
        case 2: { auto* b = static_cast<const Bin*>(e); return (eval(b->l, p) * eval(b->r, p)) % M; }
        default: return (M - eval(static_cast<const Neg*>(e)->of, p)) % M;
    }
}

int main() {
    arena::init();
    Expr* root = build(DEPTH, 12345);
    long long total = 0;
    for (long long p = 0; p < 8; p++) total = (total + eval(root, p)) % M;
    emit(count);
    emit(total);
    return 0;
}
