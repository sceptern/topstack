// V67: a divisor that reaches zero
#include <cstdio>
#include <topstack/grow_buf.hpp>
void f(int n) {
    if (n < 1 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int i = 0; i < n; ++i) {
        if (!a.push(i)) return;
    }
    int s = 100;
    int d = n;
    while (d >= 0) {
        s = s + s / d;
        d--;
    }
    s = s + a[0];
    std::printf("%d\n", s);
}
int main() { f(3); }
