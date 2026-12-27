#include <topstack/grow_buf.hpp>

// V26, V91: a class with virtual functions holds numbers and pointers, not a buffer.
namespace {
struct Shape {
    topstack::GrowBuf<int> pts;
    virtual int area() { return 0; }
};
}

void run(int n) {
    Shape s;
    if (!s.pts.push(n)) return;
}
