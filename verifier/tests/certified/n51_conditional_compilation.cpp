#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// Conditional compilation could give clang (which the comparison uses) and the real
// compiler different code.
#ifdef __clang__
#define LIMIT 4
#else
#define LIMIT 5
#endif
void cond(int n) {
    topstack::GrowBuf<int> b;
    for (int k = 0; k < LIMIT; k++) {
        if (!b.push(k)) return;
    }
}
