#include <topstack/grow_buf.hpp>

// A global object's constructor runs before main, outside any TopStack stack: it may only
// do scalar work on the object's fields (V26), not push into a GrowBuf.
namespace {
struct Log {
    int count = 0;
    topstack::GrowBuf<int> items;
    Log() {
        count = 1;
        if (!items.push(0)) return;
    }
};
}
static Log log_;

void note(int v) {
    if (!log_.items.push(v)) return;
    log_.count = log_.count + 1;
}
