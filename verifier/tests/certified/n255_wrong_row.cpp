// V67: a column past its row, in the last row
#include <cstdio>
#include <topstack/grow_buf.hpp>
void f(int n) {
    if (n < 1 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int i = 0; i < n; ++i) {
        if (!a.push(i)) return;
    }
    int s = 0;
    topstack::GrowBuf<int> g;
    int cells = n * n;
    for (int k = 0; k < cells; ++k) {
        if (!g.push(0)) return;
    }
    int r = 0;
    while (r < n) {
        s = s + g[r * n + n];
        r++;
    }
    s = s + a[0];
    std::printf("%d\n", s);
}
int main() { f(3); }
