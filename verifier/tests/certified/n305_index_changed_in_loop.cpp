// V72: the inner loop moves `at`, which the outer one had set to a good index.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

void f(int n) {
    topstack::Scope sc;
    if (n < 2 || n > 50) return;
    topstack::GrowBuf<int> b;
    for (int k = 0; k < n; ++k) { if (!b.push(k)) return; }
    int at = 0;
    for (int i = 0; i < n; ++i) {
        at = i;
        for (int j = 0; j < 2; ++j) { at = at + j; }
        int x = b[at];
        std::printf("%d\n", x);
    }
}
int main() { f(5); }
