// V67: an index that can wrap around
#include <cstdio>
#include <topstack/grow_buf.hpp>
void f(int n) {
    if (n < 1 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int i = 0; i < n; ++i) {
        if (!a.push(i)) return;
    }
    int s = 0;
    int k = n * 1000000 * 1000;
    if (k < n) { s = a[k]; }
    std::printf("%d\n", s);
}
int main() { f(3); }
