#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// The comparison reads size_t as unsigned long (E11), which is right only if nothing in
// the file declares that name: here an ordinary function has a parameter named size_t,
// and typedef_rules rejects the file.
int scale(int size_t) {
    return size_t * 2;
}

void root(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; i++) {
        if (!b.push(i)) return;
    }
}
