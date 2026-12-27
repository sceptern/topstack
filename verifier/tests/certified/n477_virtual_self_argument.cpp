// V93: an object that gets its own address while it is made
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct A { int n; explicit A(A* o) : n(1) { if (o != nullptr) { int k = o->f(); n = k; } } virtual int f() { return 1; } };
struct B : A { int d = 0; explicit B(A* o) : A(o) {} int f() override { return 10 / d; } };
}
void topstack_main() {
    topstack::Scope s;
    B x(&x); int a = x.n;
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
