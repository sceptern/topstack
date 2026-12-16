#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// A double stored into a float without a cast (C++ rounds silently; Goose asks for a cast).
void narrow(int n) {
    topstack::GrowBuf<float> b;
    double d = n * 0.1;
    float f = d;
    if (!b.push(f)) return;
}
