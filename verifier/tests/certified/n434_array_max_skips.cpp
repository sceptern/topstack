// V92: the loop for the largest value looks at every other one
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
    int m = a[0];
    int i = 1;
    while (i < n) {
        if (a[i] > m) {
            m = a[i];
        }
        i = i + 2;
    }
    topstack::GrowBuf<int> c;
    int t = m + 1;
    for (int k = 0; k < t; k++) {
        if (!c.push(0)) return;
    }
    for (int j = 0; j < n; j++) {
        int v = a[j];
        if (v >= 0) {
            c[v] = 1;
        }
    }
}
int main() {
    topstack_main();
    return 0;
}
