#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <cstdio>

// Ordinary code gets the address of a TopStack-side int: it could change it later, out of
// sight of the checker. (V22: `int* q = &x;` used only as `*q` is certified code, another
// name for x; here q is handed to ordinary code.)
void leak(int n) {
    topstack::GrowBuf<int> b;
    int x = n;
    int* q = &x;
    std::sscanf("5", "%d", q);
    if (x >= 0 && x < b.size()) {
        b[x] = 1;
    }
}
