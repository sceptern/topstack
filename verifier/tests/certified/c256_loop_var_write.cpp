// V98: refused before for its form (V98 reads these loops and names).
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>
void bad(int n) {
    topstack::GrowBuf<int> b;
    for (int k = 0; k < n; k++) {
        k = 0;
    }
}
