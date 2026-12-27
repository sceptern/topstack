// V93: recursion that reads a buffer, with the index tested
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Expr { virtual int eval(topstack::GrowBuf<int>& vars) const = 0; };
struct Var : Expr { int at; explicit Var(int i) : at(i) {} int eval(topstack::GrowBuf<int>& vars) const override { int i = at; if (i < 0 || i >= static_cast<int>(vars.size())) return 0; int x = vars[i]; return x; } };
struct Neg : Expr { const Expr* a; explicit Neg(const Expr* x) : a(x) {} int eval(topstack::GrowBuf<int>& vars) const override { const Expr* p = a; if (!p) return 0; int v = p->eval(vars); return 0 - v; } };
}
void topstack_main() {
    topstack::Scope s;
    topstack::GrowBuf<int> v; if (!v.push(5)) return; Var* x = topstack::make<Var>(9000); if (!x) return; Neg* n = topstack::make<Neg>(x); if (!n) return; const Expr* e = n; int a = e->eval(v);
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
