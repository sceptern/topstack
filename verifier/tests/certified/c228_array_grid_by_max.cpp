// V92: a grid as wide as the largest value: `j` goes up to a stored value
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
    for (int i = 1; i < n; i++) {
        if (a[i] > m) {
            m = a[i];
        }
    }
    topstack::GrowBuf<int> g;
    int t = m * n;
    for (int k = 0; k < t; k++) {
        if (!g.push(0)) return;
    }
    for (int i = 0; i < n; i++) {
        int j = 0;
        while (j < a[i]) {
            g[i * m + j] = 1;
            j++;
        }
    }
}
int main() {
    topstack_main();
    return 0;
}
