// V92: the loop for the largest value stops one short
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
    int n1 = n - 1;
    for (int i = 1; i < n1; i++) {
        if (a[i] > m) {
            m = a[i];
        }
    }
    topstack::GrowBuf<int> c;
    int t = m + 1;
    for (int k = 0; k < t; k++) {
        if (!c.push(0)) return;
    }
    for (int i = 0; i < n; i++) {
        int v = a[i];
        if (v >= 0) {
            c[v] = 1;
        }
    }
}
int main() {
    topstack_main();
    return 0;
}
