#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
struct P {
    int x = 0;
};
void bad(int n) {
    topstack::GrowBuf<P> b;
    if (!b.push(P{n})) return;
    P* p = &b[0];
    b.truncate(0);
    p->x = 1;
}
