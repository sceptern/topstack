// V93: methods, a constructor and a destructor written outside their class
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Expr { int tag; Expr(int t = 7); virtual int eval() const = 0; virtual ~Expr(); int twice() const; };
struct Num : Expr { int value; explicit Num(int v); int eval() const override; };
}
static int helper(int k) { return k + 1; }
Expr::Expr(int t) : tag(t) {}
Expr::~Expr() {}
int Expr::twice() const { int v = eval(); return 2 * v + tag; }
Num::Num(int v) : value(v) {}
int Num::eval() const { int z = value; return z + 1; }
void topstack_main() {
    topstack::Scope s;
    Num* n = topstack::make<Num>(2); if (!n) return;
    Expr* e = n; int a = e->twice(); int b = helper(a); a = b;
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
