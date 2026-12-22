// V67: the index changes between the test and the access
#include <cstdio>
#include <topstack/grow_buf.hpp>
void f(int n) {
    if (n < 1 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int i = 0; i < n; ++i) {
        if (!a.push(i)) return;
    }
    int s = 0;
    int i = n - 1;
    if (i >= 0 && i < a.size()) {
        i = i + 1;
        s = a[i];
    }
    std::printf("%d\n", s);
}
int main() { f(3); }
