#include <topstack/grow_buf.hpp>

// V23: a pointer to a local is another name for it only while it is never re-pointed;
// one that moves between locals is outside the subset.
void pick(int n) {
    int a = 1;
    int b = 2;
    int* p = &a;
    if (n > 3) p = &b;
    *p = 7;
    topstack::GrowBuf<int> out;
    if (!out.push(a + b)) return;
}
