#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// A struct is returned as a named object: `Pt r{a, b}; return r;`.
struct Pt {
    int x = 0;
    int y = 0;
};
Pt make(int a, int b) {
    return Pt{a, b};
}
void run(int n) {
    topstack::GrowBuf<int> b;
    Pt p = make(n, 2);
    if (!b.push(p.x)) return;
}
