// V72: a helper called in the inner loop empties the buffer.
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

static void drop(topstack::GrowBuf<int>& b, int j) { if (j == 1) { b.clear(); } }
void f(int n) {
    topstack::Scope sc;
    if (n < 2 || n > 50) return;
    topstack::GrowBuf<int> b;
    for (int k = 0; k < n; ++k) { if (!b.push(k)) return; }
    int i = 0;
    while (i < n) {
        for (int j = 0; j < i; ++j) { drop(b, j); }
        b[i] = i;
        i++;
    }
}
int main() { f(5); }
