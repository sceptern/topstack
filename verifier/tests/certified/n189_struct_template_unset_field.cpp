// V39 (refused): a struct template's field `T v;` filled with int would be left unset.
#include <iostream>
#include <topstack/grow_buf.hpp>

namespace {
struct Pt { int x = 0; int y = 0; };
template <class T>
struct Box { T v; int n = 0; };
}

void run(int n) {
    Box<int> b;
    b.v = n; b.n = 3;
    b.v = b.v + b.n;
    int t = b.v;
    topstack::GrowBuf<int> g;
    if (!g.push(t)) return;
    int u = g[0];
    std::cout << u << "\n";
}
