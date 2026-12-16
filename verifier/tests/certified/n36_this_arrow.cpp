#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// Fields are written without this->.
namespace {
struct Counter {
    int n = 0;
    void inc() {
        this->n = n + 1;
    }
};
}

void counter_demo(int k) {
    Counter c;
    topstack::GrowBuf<int> b;
    c.inc();
}