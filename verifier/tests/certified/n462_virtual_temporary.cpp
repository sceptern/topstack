// V93: an object made by a conversion
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n; A(int v) : n(v) {} virtual int f() const { return 10 / n; } };
}
static int g(const A& z) { int x = z.f(); return x; }
void topstack_main() {
    topstack::Scope s;
    int a = g(0);
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
