// V91: a call on a local object (V89: certified, with the line NOT PROVED)
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
namespace {
struct Shape { int id = 0; virtual int area(int k) { return k; } };
struct Circle : Shape { int r = 0; int area(int k) override { return 10 / k; } };
}
void topstack_main() { topstack::GrowBuf<int> buf; if (!buf.push(1)) { return; } Circle c; int a = c.area(0); std::printf("%d\n", a); }
int main() { topstack_main(); return 0; }
