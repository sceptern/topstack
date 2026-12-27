// V91: a call through null; no override reads a field, so nothing but the call itself shows it
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area() const { return 0; } };
struct Circle : Shape { int r = 0; int area() const override { return 3; } };
struct Square : Shape { int w = 0; int area() const override { return 4; } };
}
void topstack_main() {
    topstack::Scope s;
    const Shape* p = nullptr;
    int a = p->area();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
