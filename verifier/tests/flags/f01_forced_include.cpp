#include <topstack/grow_buf.hpp>
void process() {
    topstack::GrowBuf<int> b;
    if (!b.push(10)) return;
    if (!b.push(20)) return;
    b[1] = 30;
}
