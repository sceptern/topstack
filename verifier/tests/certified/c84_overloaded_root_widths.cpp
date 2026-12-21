#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V37: both overloads of run are roots (V35 refused this).
void run(int n) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    int k = n;
    std::cout << k << "\n";
}
void run(long long n) {
    topstack::GrowBuf<long long> b;
    if (!b.push(n)) return;
    long long k = n;
    std::cout << k << "\n";
}
