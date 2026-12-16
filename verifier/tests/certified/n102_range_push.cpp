#include <topstack/grow_buf.hpp>

// A range for over a buffer that grows inside the loop: C++ fixed the end before the
// loop, and a push could leave its iterators behind.
void grow_while_walking(int n) {
    topstack::GrowBuf<int> xs;
    if (!xs.push(n)) return;
    for (int x : xs) {
        if (x < 100) {
            if (!xs.push(x + 1)) return;
        }
    }
}
