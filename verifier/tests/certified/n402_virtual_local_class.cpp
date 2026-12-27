// V91: a class in a function that joins the family
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area() const { return 0; } };
struct Circle : Shape { int r = 0; int area() const override { return 3 * r; } };
struct Square : Shape { int w = 0; int area() const override { return w * w; } };
}
void topstack_main() {
    topstack::Scope s;
    struct Tri : Shape { int area() const override { int z = 0; return 1 / z; } }; Tri t; const Shape& p = t; int a = p.area();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
