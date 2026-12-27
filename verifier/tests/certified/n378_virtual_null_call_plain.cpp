// V91: the same with a method that is not virtual
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area(int k) { return k; } int one() { return 1; } };
struct Circle : Shape { int r = 0;  };
}
void topstack_main() {
    topstack::Scope s;
    Shape* p = nullptr;
    int a = p->one();
    std::printf("%d\n", a);
}
int main() { topstack_main(); return 0; }
