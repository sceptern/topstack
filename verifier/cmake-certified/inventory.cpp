#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// V7: plain data structs in a GrowBuf, a local struct that owns a buffer and a
// pointer into it, helpers taking them by reference, and plain arithmetic (-fwrapv).
struct Item {
    int id = 0;
    int qty = 0;
    char kind = 'a';
};

struct Shelf {
    topstack::GrowBuf<Item> items;
    int total = 0;
    Item* biggest = nullptr;
};

static bool stock(Shelf& s, int id, int qty) {
    if (!s.items.push(Item{id, qty, 'a'})) return false;
    s.total = s.total + qty;
    return true;
}

static bool count_kind(topstack::GrowBuf<Item>& items, char k, int& out) {
    int i = 0;
    out = 0;
    while (i < items.size()) {
        if (items[i].kind == k) {
            out = out + 1;
        }
        i = i + 1;
    }
    return true;
}

void inventory(int n) {
    Shelf s;
    for (int k = 0; k < n; k++) {
        if (!stock(s, k, k * 3 + 1)) return;
    }
    int best = 0;
    int i = 0;
    while (i < s.items.size()) {
        if (s.items[i].qty > best) {
            best = s.items[i].qty;
            Item* it = &s.items[i];
            s.biggest = it;
        }
        i = i + 1;
    }
    if (s.biggest != nullptr) {
        s.biggest->kind = 'b';
    }
    int as = 0;
    if (!count_kind(s.items, 'a', as)) return;
}
