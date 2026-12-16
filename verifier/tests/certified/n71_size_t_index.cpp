#include <cstddef>
#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// One past the end with a size_t index: rejected (Goose cannot show k < b.size()).
void root(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; i++) {
        if (!b.push(i)) return;
    }
    std::size_t k = b.size();
    if (k > 0) {
        b[k] = 0;
    }
}
