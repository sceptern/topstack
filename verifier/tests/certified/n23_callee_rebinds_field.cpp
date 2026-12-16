#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
struct Holder {
    topstack::GrowBuf<int> items;
    int* top = nullptr;
};
bool forget(Holder& h) {
    h.top = nullptr;
    return true;
}
void bad(int n) {
    Holder h;
    if (!h.items.push(n)) return;
    int* t = &h.items[0];
    h.top = t;
    if (h.top != nullptr) {
        if (!forget(h)) return;
        *h.top = 1;
    }
}
