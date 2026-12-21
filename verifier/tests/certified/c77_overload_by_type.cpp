#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V35: two overloads that differ only in the parameter's type. A call with an int
// argument means scale(int); with a long long, scale(long long).
static long long scale(long long x) { return x * 2; }
static long long scale(int x) { return x * 3; }

void run(int n) {
    topstack::GrowBuf<long long> b;
    long long w = n;
    for (int i = 0; i < 4; ++i) {
        if (!b.push(scale(i) + scale(w))) return;
    }
    long long s = 0;
    for (long long v : b) s = s + v;
    std::cout << s << "\n";
}
