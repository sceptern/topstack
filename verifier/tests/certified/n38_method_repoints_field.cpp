#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A method may not re-point a pointer field of its object (the mirror passes it by value).
struct Cursor {
    int* at = nullptr;
    topstack::GrowBuf<int> data;
    void forget() {
        at = nullptr;
    }
};

void cursor_demo(int n) {
    Cursor c;
    c.forget();
}