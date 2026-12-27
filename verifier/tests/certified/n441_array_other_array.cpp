// V92: the values of another array
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
void topstack_main() {
    topstack::GrowBuf<int> a;
    if (!a.push(5)) return;
    if (!a.push(3)) return;
    if (!a.push(9)) return;
    int n = 3;
    topstack::GrowBuf<int> b;
    if (!b.push(40)) return;
    if (!b.push(1)) return;
    if (!b.push(2)) return;
    topstack::GrowBuf<int> c;
    for (int k = 0; k < 10; k++) {
        if (!c.push(0)) return;
    }
    for (int i = 0; i < n; i++) {
        int v = a[i];
        int w = b[i];
        c[v] = 1;
        c[w] = 1;
    }
}
int main() {
    topstack_main();
    return 0;
}
