#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V35: overloads that call each other, one of them recursive.
static int digits(int x) {
    if (x < 10) return 1;
    int rest = digits(x / 10);
    return 1 + rest;
}
static int digits(long long x) {
    int low = static_cast<int>(x % 1000000);
    int high = static_cast<int>(x / 1000000);
    if (high > 0) {
        int h = digits(high);
        return 6 + h;
    }
    int l = digits(low);
    return l;
}

void run(int n) {
    topstack::GrowBuf<int> b;
    long long big = n;
    big = big * 1000000 + 7;
    for (int i = 1; i < 4; ++i) {
        int a = digits(i * n);
        int c = digits(big);
        if (!b.push(a + c)) return;
    }
    int s = 0;
    for (int v : b) s = s + v;
    std::cout << s << "\n";
}
