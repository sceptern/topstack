// V40: a struct template instance as another instance's argument, Box<Box<Pt>>, as a field
// of a struct and as a local.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

namespace {
struct Pt { int x = 0; int y = 0; };

template <class T>
struct Box {
    T v;
    int tag = 1;
};

struct Holder {
    Box<Box<Pt>> bb;
    Box<Pt> b;
    void bump(int k) {
        bb.v.v.x = bb.v.v.x + k;
        b.v.y = b.v.y + bb.v.tag;
    }
};
}

void run(int n) {
    topstack::Scope s;
    topstack::GrowBuf<int> g;
    for (int i = 0; i < n; ++i) if (!g.push(i)) return;
    Holder h;
    int t = 0;
    for (int i = 0; i < n; ++i) {
        h.bump(i);
        t = t + h.bb.v.v.x + h.b.v.y;
    }
    Box<Box<Pt>> local;
    local.v.v.y = t;
    int r = local.v.v.y + local.v.tag + local.tag;
    std::printf("%d %d\n", t, r);
}
