// V93: a call on an object whose Scope has ended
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
void topstack_main() {
    topstack::Scope s;
    const Expr* e = nullptr; int n = 1; if (n > 0) { topstack::Scope t; Num* k = topstack::heap_new<Num>(3); e = k; }
    if (!e) return; int a = e->eval();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
