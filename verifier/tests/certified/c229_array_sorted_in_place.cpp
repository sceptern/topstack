// V92: swaps keep the values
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
    for (int i = 0; i < n; i++) {
        for (int j = i + 1; j < n; j++) {
            if (a[j] < a[i]) {
                int t = a[i];
                a[i] = a[j];
                a[j] = t;
            }
        }
    }
    topstack::GrowBuf<int> c;
    for (int k = 0; k < 10; k++) {
        if (!c.push(0)) return;
    }
    for (int i = 0; i < n; i++) {
        int v = a[i];
        c[v] = 1;
    }
}
int main() {
    topstack_main();
    return 0;
}
