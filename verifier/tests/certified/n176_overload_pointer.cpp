#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V35: refused: a function pointer to an overloaded function.
static int twice(int x) { return x * 2; }
static long long twice(long long x) { return x * 2; }

void run(int n) {
    topstack::GrowBuf<int> b;
    long long w = n;
    long long t = twice(w);
    int (*f)(int) = &twice;
    int r = f(n);
    if (!b.push(r)) return;
    std::cout << t << "\n";
}
