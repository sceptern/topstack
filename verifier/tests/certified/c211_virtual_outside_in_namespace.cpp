// V93: the same, inside the unnamed namespace
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Expr { int tag; Expr(int t = 7); virtual int eval() const = 0; };
struct Num : Expr { int value; Num(int v); int eval() const override; };
static int helper(int k) { return k + 1; }
Expr::Expr(int t) : tag(t) {}
Num::Num(int v) : Expr(v * 2), value(v) {}
int Num::eval() const { return value + tag; }
}
void topstack_main() {
    topstack::Scope s;
    Num* n = topstack::make<Num>(2); if (!n) return;
    Expr* e = n; int a = e->eval(); int b = helper(a); a = b;
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
