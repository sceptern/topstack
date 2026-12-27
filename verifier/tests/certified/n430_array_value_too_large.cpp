// V92: a later value is one too large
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
    if (!a.push(10)) return;
    n = 4;
    topstack::GrowBuf<int> c;
    for (int k = 0; k < 10; k++) {
        if (!c.push(0)) return;
    }
    for (int i = 0; i < n; i++) {
        int v = a[i];
        c[v] = c[v] + 1;
    }
    int r = c[3];
    std::printf("%d\n", r);
}
int main() {
    topstack_main();
    return 0;
}
