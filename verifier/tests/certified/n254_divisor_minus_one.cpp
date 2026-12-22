// V67: INT_MIN / -1 overflows
#include <cstdio>
#include <topstack/grow_buf.hpp>
void f(int n) {
    if (n < 1 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int i = 0; i < n; ++i) {
        if (!a.push(i)) return;
    }
    int s = 0;
    int d = 0 - 1;
    s = a[0] / d;
    std::printf("%d\n", s);
}
int main() { f(3); }
