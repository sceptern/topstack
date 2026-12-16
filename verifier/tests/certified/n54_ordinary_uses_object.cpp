#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// Ordinary code may not use a struct whose constructor, destructor or methods are
// certified only where certified code runs them. (A function that names such a struct
// is certified code; a global is ordinary code.)
struct Box {
    int size = 0;
    topstack::GrowBuf<int> items;
    bool add(int v) {
        if (!items.push(v)) return false;
        size = size + 1;
        return true;
    }
};

void boxes(int n) {
    Box b;
    if (!b.add(n)) return;
}

Box shared_box;
