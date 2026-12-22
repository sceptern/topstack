// V67: the buffer is cut inside the loop that reads it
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
        s = s + a[i];
        a.truncate(a.size() - 1);
        i++;
    }
    std::printf("%d\n", s);
}
int main() { f(3); }
