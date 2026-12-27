// V91: a call through a reference to a local object
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area(int k) { return k; } int go(int k) { return area(k); } };
struct Circle : Shape { int r = 0; int area(int k) override { return 10 / k; } };
}
void topstack_main() { topstack::GrowBuf<int> buf; if (!buf.push(1)) { return; } Circle c; Shape& s = c; int a = s.area(0); std::printf("%d\n", a); }
int main() { topstack_main(); return 0; }
