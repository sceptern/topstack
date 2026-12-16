#include <topstack/grow_buf.hpp>

// A global GrowBuf holds whatever earlier calls left in it: a root may not assume it
// is empty, or that it has any element, without testing its size.
static topstack::GrowBuf<int> history;

void read_first(int v) {
    if (!history.push(v)) return;
    int x = history[1];
    history.clear();
}
