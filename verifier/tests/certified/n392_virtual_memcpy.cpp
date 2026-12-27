// V91: memcpy would change an object's class
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <cstring>
namespace {
struct Shape { int id = 0; virtual int area() const { return 0; } };
struct Circle : Shape { int r = 0; int area() const override { return 3 * r; } };
struct Square : Shape { int w = 0; int area() const override { return w * w; } };
}
void topstack_main() {
    topstack::Scope s;
    Circle x; Square y; std::memcpy(&x, &y, 8); int a = x.area();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
