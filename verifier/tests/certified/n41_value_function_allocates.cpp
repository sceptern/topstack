#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V76: null is a value here, not a failure: write std::abort() instead.
static int* fresh(topstack::GrowBuf<int>& b, int v) {
    int* p = b.push(v);
    if (!p) return nullptr;
    return p;
}

void use_fresh(int v) {
    topstack::GrowBuf<int> b;
    int* q = fresh(b, v);
}