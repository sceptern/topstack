#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A returned pointer still points into the buffer it came from: clearing the buffer
// leaves it dangling.
int* pick(topstack::GrowBuf<int>& a, int i) {
    int* p = nullptr;
    if (i >= 0 && i < a.size()) {
        int* q = &a[i];
        p = q;
    }
    return p;
}

void use_pick(int n) {
    topstack::GrowBuf<int> a;
    if (!a.push(n)) return;
    int* p = pick(a, 0);
    a.clear();
    if (p != nullptr) {
        *p = 1;
    }
}