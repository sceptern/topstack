// V93: the base's constructor first, then the fields as they are declared, then the body
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Base { int a; int b; Base(int x) : a(x) { b = a + 1; a = b * 2; } virtual int sum() const { return a + b; } };
struct Mid : Base { int c; int d = 5; Mid(int x, int y = 4) : c(y + x), Base(x + 1) { d = d + c; } int sum() const override { return a + b + c + d; } };
}
void topstack_main() {
    topstack::Scope s;
    Mid* m = topstack::make<Mid>(3); if (!m) return; Base* p = m; int r = p->sum(); Mid o(1, 2); int s2 = o.sum(); Base z{7}; int s3 = z.sum(); std::printf("%d %d %d\n", r, s2, s3);
}
int main() { topstack_main(); return 0; }
