// V98: refused before for its form (V98 reads these loops and names).
#include <topstack/grow_buf.hpp>

// A reference to a local, then a new local of the referenced name in an inner block:
// the reference names the outer variable, a second declaration of that name is refused.
void run(int n) {
    topstack::GrowBuf<int> b;
    int total = n;
    int& t = total;
    if (n > 0) {
        int total = 5;
        t = t + total;
    }
    if (!b.push(total)) return;
}
