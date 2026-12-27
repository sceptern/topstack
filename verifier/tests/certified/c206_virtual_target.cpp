// V93: constructors, an abstract class and recursion
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
// The goal: this file, as it is, certifies. Each child is read into a variable and tested before it is used.
namespace {
struct Expr { virtual int eval() const = 0; };
struct Num : Expr { int value; explicit Num(int v) : value(v) {} int eval() const override { return value; } };
struct Add : Expr { const Expr* a; const Expr* b; Add(const Expr* x, const Expr* y) : a(x), b(y) {} int eval() const override { const Expr* p = a; const Expr* q = b; if (!p || !q) return 0; int l = p->eval(); int r = q->eval(); return l + r; } };
struct Mul : Expr { const Expr* a; const Expr* b; Mul(const Expr* x, const Expr* y) : a(x), b(y) {} int eval() const override { const Expr* p = a; const Expr* q = b; if (!p || !q) return 0; int l = p->eval(); int r = q->eval(); return l * r; } };
}
void topstack_main() {
    topstack::Scope s;
    Num* two = topstack::make<Num>(2); if (!two) return;
    Num* three = topstack::make<Num>(3); if (!three) return;
    Add* sum = topstack::make<Add>(two, three); if (!sum) return;
    Num* four = topstack::make<Num>(4); if (!four) return;
    Mul* all = topstack::make<Mul>(sum, four); if (!all) return;
    const Expr* e = all;
    int r = e->eval();
    std::printf("%d\n", r);
}
int main() { topstack_main(); return 0; }
