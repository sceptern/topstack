#include <topstack/grow_buf.hpp>

// int arithmetic stored back into a short: the conversion can change the value.
void narrow(int n) {
    topstack::GrowBuf<short> b;
    short s = 1;
    s = s + n;
    if (!b.push(s)) return;
}
