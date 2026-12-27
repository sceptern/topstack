// V92: the largest is looked for from 0, but the values may be used below 0
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
void topstack_main() {
    topstack::GrowBuf<int> a;
    if (!a.push(-5)) return;
    if (!a.push(3)) return;
    int m = 0;
    for (int i = 0; i < 2; i++) {
        if (a[i] > m) {
            m = a[i];
        }
    }
    topstack::GrowBuf<int> c;
    int t = m + 1;
    for (int k = 0; k < t; k++) {
        if (!c.push(0)) return;
    }
    for (int i = 0; i < 2; i++) {
        int v = a[i];
        c[v] = 1;
    }
}
int main() {
    topstack_main();
    return 0;
}
