// V92: the largest value found by a function
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
static int largest(topstack::GrowBuf<int>& a, int n) {
    int m = a[0];
    for (int i = 1; i < n; i++) {
        if (a[i] > m) {
            m = a[i];
        }
    }
    return m;
}
void topstack_main() {
    topstack::GrowBuf<int> a;
    if (!a.push(5)) return;
    if (!a.push(3)) return;
    if (!a.push(9)) return;
    int n = 3;
    int m = largest(a, n);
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
