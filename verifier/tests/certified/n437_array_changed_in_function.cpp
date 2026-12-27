// V92: a function writes a value that is too large
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
static void spoil(topstack::GrowBuf<int>& a) {
    if (a.size() > 1) {
        a[1] = 50;
    }
}
void topstack_main() {
    topstack::GrowBuf<int> a;
    if (!a.push(5)) return;
    if (!a.push(3)) return;
    if (!a.push(9)) return;
    int n = 3;
    topstack::GrowBuf<int> c;
    for (int k = 0; k < 10; k++) {
        if (!c.push(0)) return;
    }
    spoil(a);
    for (int i = 0; i < n; i++) {
        int v = a[i];
        c[v] = 1;
    }
}
int main() {
    topstack_main();
    return 0;
}
