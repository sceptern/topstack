#include <topstack/grow_buf.hpp>
#include <topstack/ref.hpp>
#include <topstack/stack.hpp>

// V26: non-null links are certified, but like any link one stays within its own buffer
// (Goose: the same root). Here a link in `items` points into `ints`.
struct Item {
    int key = 0;
    topstack::Ref<int> best;
};

void nonnull(int n) {
    topstack::GrowBuf<int> ints;
    int* x = ints.push(n);
    if (!x) return;
    topstack::GrowBuf<Item> items;
    Item* p = items.push(n, x);
    if (!p) return;
}
