#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V35: refused: two overloads defined on one line.
static int sq(int x) { return x * x; } static long long sq(long long x) { return x * x; }

void run(int n) {
    topstack::GrowBuf<long long> b;
    long long w = n;
    if (!b.push(sq(n) + sq(w))) return;
    int k = n;
    std::cout << k << "\n";
}
