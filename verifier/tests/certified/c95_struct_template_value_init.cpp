// V44: a struct template's field written `T v{};` is value-initialized: zero when T is a number,
// the struct's own initializers when T is a struct, so Box<Box<int>> and Box<Pt> both certify.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
namespace {
template <class T>
struct Box {
    T v{};
    int tag = 1;
};
struct Pt { int x = 2; int y = 3; };
}
void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    Box<Box<int>> x;
    Box<Pt> p;
    x.tag = n;
    x.v.v = x.v.v + 4;
    int r = x.tag + x.v.tag + x.v.v + p.v.y;
    std::printf("%d\n", r);
}
