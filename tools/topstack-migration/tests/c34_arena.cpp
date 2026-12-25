// V77: a calculator whose tree lives in an arena of its own, C style, and a list on a C++ arena class with placement new.
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <new>
typedef struct { char *mem; size_t used; size_t cap; } Arena;
static void *arena_alloc(Arena *a, size_t size) {
    size_t pad = (8 - (a->used & 7)) & 7;
    if (a->used + pad + size > a->cap) { fprintf(stderr, "arena full\n"); exit(1); }
    void *p = a->mem + a->used + pad;
    a->used += pad + size;
    return p;
}
static void arena_reset(Arena *a) { a->used = 0; }
struct Expr { int op; long val; Expr *lhs; Expr *rhs; };
static Expr *number(Arena *a, long v) {
    Expr *e = (Expr *)arena_alloc(a, sizeof(Expr));
    e->op = 0; e->val = v; e->lhs = NULL; e->rhs = NULL;
    return e;
}
static Expr *binary(Arena *a, int op, Expr *l, Expr *r) {
    Expr *e = (Expr *)arena_alloc(a, sizeof(Expr));
    e->op = op; e->val = 0; e->lhs = l; e->rhs = r;
    return e;
}
static long eval(Expr *e) {
    if (e == NULL) return 0;
    if (e->op == 0) return e->val;
    long l = eval(e->lhs), r = eval(e->rhs);
    if (e->op == 1) return l + r;
    if (e->op == 2) return l - r;
    return l * r;
}
class Pool {
public:
    Pool() : at_(nullptr), left_(0), blocks_(0) {}
    char *take(size_t n) {
        if (n > left_) { at_ = new char[4096]; left_ = 4096; blocks_++; }
        char *p = at_; at_ += n; left_ -= n;
        return p;
    }
private:
    char *at_; size_t left_; int blocks_;
};
struct Item { int v; Item *next; Item(int x, Item *n) : v(x), next(n) {} };
static Item *cons(Pool *pool, int v, Item *rest) { return new (pool->take(sizeof(Item))) Item(v, rest); }
int main() {
    Arena arena;
    arena.mem = (char *)malloc(1 << 20); arena.used = 0; arena.cap = 1 << 20;
    long total = 0;
    for (int i = 1; i <= 5; i++) {
        Expr *e = number(&arena, i);
        for (int k = 1; k <= i; k++) e = binary(&arena, k % 3 + 1, e, number(&arena, k));
        long v = eval(e);
        printf("%ld ", v);
        total += v;
        arena_reset(&arena);
    }
    printf("= %ld\n", total);
    Pool pool;
    Item *list = nullptr;
    for (int i = 0; i < 6; i++) list = cons(&pool, i * i, list);
    int sum = 0;
    for (Item *p = list; p != nullptr; p = p->next) sum += p->v;
    printf("%d\n", sum);
    free(arena.mem);
    return 0;
}
