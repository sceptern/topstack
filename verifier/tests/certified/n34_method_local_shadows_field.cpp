#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A method local with the name of a field.
struct Box {
    int size = 0;
    topstack::GrowBuf<int> items;
    bool grow(int n) {
        int size = n;
        if (!items.push(size)) return false;
        return true;
    }
};

void box_demo(int n) {
    Box b;
    if (!b.grow(n)) return;
}