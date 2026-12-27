// V91: virtual functions of local objects and through references
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area(int k) { return k; } int go(int k) { int x = area(k); return x + 1; } };
struct Circle : Shape { int r = 0; int area(int k) override { r = r + 1; return 3 * r + k; } };
}
void topstack_main() {
    topstack::Scope s;
    Circle c; c.r = 4; Shape z;
    int a = c.area(2); Shape& m = c; int b = m.area(1); int d = c.go(5); int e = z.area(9); int f = c.r; std::printf("%d %d %d %d %d\n", a, b, d, e, f);
}
int main() { topstack_main(); return 0; }
