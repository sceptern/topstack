// V67: `n - 1` wraps for the smallest int
#include <cstdio>
#include <topstack/grow_buf.hpp>
void f(int n) {
    topstack::GrowBuf<int> a;
    for (int i = 0; i < n; ++i) {
        if (!a.push(i)) return;
    }
    int s = 0;
    int i = n - 1;
    while (i >= 0) {
        s = s + a[i];
        i--;
    }
    std::printf("%d\n", s);
}
int main() { f(3); }
