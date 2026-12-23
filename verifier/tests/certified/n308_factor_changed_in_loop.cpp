// V72: `n` changes in the loop, so the size that was `n * cols` before it is not that now.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

void f(int n, int cols) {
    topstack::Scope sc;
    if (n < 2 || n > 50 || cols < 2 || cols > 50) return;
    topstack::GrowBuf<int> b;
    int cells = n * cols;
    for (int k = 0; k < cells; ++k) { if (!b.push(k)) return; }
    for (int i = 0; i < 3; ++i) { n = n + 1; }
    for (int r = 0; r < n; ++r) {
        for (int c = 0; c < cols; ++c) { b[r * cols + c] = 0; }
    }
}
int main() { f(3, 4); }
