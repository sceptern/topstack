// V40 (refused): Box<Box<int>> fills the inner Box's field `T v;` with an int, left unset.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

namespace {
template <class T>
struct Box {
    T v;
    int tag = 1;
};
}

void run(int n) {
    topstack::Scope s;
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    Box<Box<int>> x;
    x.tag = n;
    int r = x.tag + x.v.tag;
    std::printf("%d\n", r);
}
