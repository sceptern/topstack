// V39: a struct template's type parameter filled with a struct of the file. A field `T v;`
// holds an object of that struct; the instance Box<Pt> comes after Pt, and a struct may
// hold the instance.
#include <iostream>
#include <topstack/grow_buf.hpp>

namespace {
struct Pt { int x = 0; int y = 0; };
template <class T>
struct Box {
    T v;
    int n = 0;
    void bump(int k) { n = n + k; }
};
struct Holder {
    Box<Pt> b;
    int hits = 0;
};
}

void run(int n) {
    Holder h;
    h.b.v.x = n;
    h.b.v.y = 2;
    h.b.bump(3);
    if (h.b.v.x > 4) h.hits = 1;
    topstack::GrowBuf<int> g;
    if (!g.push(h.b.v.x + h.b.v.y + h.b.n + h.hits)) return;
    int u = g[0];
    std::cout << u << "\n";
}
