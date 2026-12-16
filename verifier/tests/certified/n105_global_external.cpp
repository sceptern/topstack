#include <topstack/grow_buf.hpp>

// A global with external linkage: another file could change it while certified code
// runs (through ordinary code an island calls).
int shared_limit = 10;

void fill(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; i++) {
        if (i < shared_limit) {
            if (!b.push(i)) return;
        }
    }
}
