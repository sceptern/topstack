// V72: the loop shrinks the buffer, so what was known about its size is gone after it.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

void f(int n) {
    topstack::Scope sc;
    if (n < 2 || n > 50) return;
    topstack::GrowBuf<int> b;
    for (int k = 0; k < n; ++k) { if (!b.push(k)) return; }
    for (int i = 0; i < 3; ++i) {
        for (int j = 0; j < 2; ++j) { if (i == 2) { b.truncate(1); } }
    }
    int x = b[n - 1];
    std::printf("%d\n", x);
}
int main() { f(5); }
