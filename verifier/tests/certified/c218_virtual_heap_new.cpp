// V93: objects made with heap_new, also by a function that returns them
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
namespace {
struct Expr { virtual ~Expr() {} virtual int eval() const = 0; };
struct Num : Expr { int value; explicit Num(int v) : value(v) {} int eval() const override { return value; } };
struct Add : Expr { const Expr* a; const Expr* b; Add(const Expr* x, const Expr* y) : a(x), b(y) {} int eval() const override { const Expr* p = a; const Expr* q = b; if (!p || !q) return 0; int l = p->eval(); int r = q->eval(); return l + r; } };
}
static Expr* number(int v) { if (v > 3) return topstack::heap_new<Num>(3); return topstack::heap_new<Num>(v); }
void topstack_main() {
    topstack::Scope s;
    Num* n = topstack::heap_new<Num>(2);
    Expr* k = number(5);
    Add* d = topstack::heap_new<Add>(n, k);
    const Expr* e = d; int a = e->eval();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
