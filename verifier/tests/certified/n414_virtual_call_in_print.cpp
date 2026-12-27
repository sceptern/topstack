// V91: a call inside printf
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area(int k) { return k; }  };
struct Circle : Shape { int r = 0; int area(int k) override { return 10 / k; } };
}
void topstack_main() {
    topstack::Scope s;
    Circle c; std::printf("%d\n", c.area(0));
}
int main() { topstack_main(); return 0; }
