#include <topstack/grow_buf.hpp>

// V23 refused a pointer to a local that moves between locals; V38 certifies it when
// every target is a number local declared before the pointer.
void pick(int n) {
    int a = 1;
    int b = 2;
    int* p = &a;
    if (n > 3) p = &b;
    *p = 7;
    topstack::GrowBuf<int> out;
    if (!out.push(a + b)) return;
}
