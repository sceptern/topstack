// V92: an element used as an index: the buffer holds 0 to n - 1, so each is in range (refused before V92)
#include <cstdio>
#include <topstack/grow_buf.hpp>
void f(int n) {
    if (n < 1 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int i = 0; i < n; ++i) {
        if (!a.push(i)) return;
    }
    int s = 0;
    int i = 0;
    while (i < n) {
        s = a[i];
        s = a[s];
        i++;
    }
    std::printf("%d\n", s);
}
int main() { f(3); }
