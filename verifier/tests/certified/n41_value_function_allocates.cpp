#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A function that returns a value cannot report failure, so it may not allocate.
int* fresh(topstack::GrowBuf<int>& b, int v) {
    int* p = b.push(v);
    if (!p) return nullptr;
    return p;
}

void use_fresh(int v) {
    topstack::GrowBuf<int> b;
    int* q = fresh(b, v);
}