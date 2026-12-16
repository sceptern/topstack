#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// A local struct that owns a GrowBuf and holds a pointer into it, passed to helpers by reference.
struct Stack {
    topstack::GrowBuf<int> items;
    int count = 0;
    int* top = nullptr;
};

static bool push_item(Stack& s, int v) {
    if (!s.items.push(v)) return false;
    s.count = s.count + 1;
    return true;
}

static bool peek(Stack& s, int& out) {
    if (s.top != nullptr) {
        out = *s.top;
    }
    return true;
}

void stack_demo(int n) {
    Stack s;
    for (int k = 0; k < n; ++k) {
        if (!push_item(s, k * 10)) return;
    }
    int last = s.count - 1;
    if (last >= 0 && last < s.items.size()) {
        int* t = &s.items[last];
        s.top = t;
    }
    int seen = -1;
    if (!peek(s, seen)) return;
}
