// V91: a family that only ordinary code uses is not looked at
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
#include <vector>
#include <memory>
struct A { virtual ~A() {} virtual int f() { return 1; } };
struct B : A { int f() override { return 2; } };
void topstack_main() { topstack::GrowBuf<int> b; if (!b.push(1)) { return; } int x = b[0]; std::printf("%d\n", x); }
int main() { std::unique_ptr<A> a = std::make_unique<B>(); std::printf("%d\n", a->f()); topstack_main(); return 0; }
