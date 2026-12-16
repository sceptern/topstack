#include <cstddef>
#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A size_t index checked against b.size() in the loop condition: Goose proves b[k] in
// bounds, as for an int index.
void root(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; i++) {
        if (!b.push(i)) return;
    }
    std::size_t k = 0;
    while (k < b.size()) {
        b[k] = 0;
        k = k + 1;
    }
}
