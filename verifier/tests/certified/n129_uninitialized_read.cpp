#include <topstack/grow_buf.hpp>
#include <iostream>
// Not every path assigns s before it is read.
static int sign_of(int v) {
    int s;
    if (v < 0) {
        s = -1;
    }
    return s;
}
void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(sign_of(n))) return;
}
