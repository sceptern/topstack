// V92: a zero is written before the values divide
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
    a[2] = 0;
    int s = 0;
    for (int i = 0; i < n; i++) {
        int p = a[i];
        s = s + 100 / p;
    }
    std::printf("%d\n", s);
}
int main() {
    topstack_main();
    return 0;
}
