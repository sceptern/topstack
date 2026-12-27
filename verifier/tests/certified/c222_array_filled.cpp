// V92: an array filled by a loop holds valid indexes
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
void topstack_main() {
    topstack::GrowBuf<int> a;
    for (int k = 0; k < 50; k++) {
        if (!a.push(k)) return;
    }
    topstack::GrowBuf<int> c;
    for (int k = 0; k < 50; k++) {
        if (!c.push(0)) return;
    }
    for (int i = 0; i < 50; i++) {
        int v = a[i];
        c[v] = 1;
    }
}
int main() {
    topstack_main();
    return 0;
}
