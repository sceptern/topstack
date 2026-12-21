#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V33: only index + 1 is allowed; index + 2 could pass int's maximum.
static long long f(topstack::GrowBuf<int>& b, int n) {
    long long s = 0;
    for (int i = 0; i < n; ++i) {
        for (int j = i + 2; j < n; ++j) {
            if (j < b.size()) s = s + b[j];
        }
    }
    return s;
}

void run(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < 10; ++i) {
        if (!b.push(i)) return;
    }
    long long s = f(b, n % 10);
    std::cout << s << "\n";
}
