#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <cstdio>

// Ordinary code takes the address of a TopStack-side int. (V21: `int& r = x;`, and V23:
// `int* r = &x;`, are certified code, other names for x; an island may not take it.)
void refer(int n) {
    topstack::GrowBuf<int> b;
    int x = n;
    std::sscanf("5", "%d", &x);
    if (x >= 0 && x < b.size()) {
        b[x] = 1;
    }
}
