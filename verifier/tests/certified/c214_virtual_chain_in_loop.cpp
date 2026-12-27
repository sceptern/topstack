// V93: a chain of objects made in a loop
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Expr { virtual ~Expr() {} virtual int eval() const = 0; };
struct Num : Expr { int value; explicit Num(int v) : value(v) {} int eval() const override { return value; } };
struct Add : Expr { const Expr* a; const Expr* b; Add(const Expr* x, const Expr* y) : a(x), b(y) {} int eval() const override { const Expr* p = a; const Expr* q = b; if (!p || !q) return 0; int l = p->eval(); int r = q->eval(); return l + r; } };
}
void topstack_main() {
    topstack::Scope s;
    Num* n = topstack::make<Num>(2); if (!n) return;
    const Expr* e = n; for (int i = 0; i < 5; i++) { Num* k = topstack::make<Num>(i); if (!k) return; Add* d = topstack::make<Add>(e, k); if (!d) return; e = d; }
    int a = e->eval();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
