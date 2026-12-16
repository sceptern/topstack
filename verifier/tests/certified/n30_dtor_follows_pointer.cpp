#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A destructor on a struct with a pointer field: C++ destroys later locals first, so
// the destructor could follow the pointer into freed memory.
struct Holder {
    int* p = nullptr;
    int seen = 0;
    ~Holder() {
        if (p != nullptr) {
            seen = *p;
        }
    }
};

void holder_demo(int n) {
    Holder h;
    topstack::Scope s;
    int* x = topstack::make<int>(n);
    if (!x) return;
    h.p = x;
}