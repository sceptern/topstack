// V92: a value is changed after the array was filled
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
    topstack::GrowBuf<int> c;
    for (int k = 0; k < 10; k++) {
        if (!c.push(0)) return;
    }
    a[1] = 77;
    for (int i = 0; i < n; i++) {
        int v = a[i];
        c[v] = 1;
    }
}
int main() {
    topstack_main();
    return 0;
}
