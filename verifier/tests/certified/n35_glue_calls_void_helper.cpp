#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// A void helper is checked only where certified code calls it, so ordinary code may
// not call it (only roots, which are checked for every argument value).
static void note(int k) {
    topstack::GrowBuf<int> b;
}

void run_notes(int k) {
    topstack::GrowBuf<int> b;
    note(k);
}

int main() {
    note(3);
    return 0;
}