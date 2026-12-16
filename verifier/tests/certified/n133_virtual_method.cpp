#include <topstack/grow_buf.hpp>

// V26: inheritance is non-virtual: a virtual function (dynamic dispatch) is not certified.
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
