#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V33: counting loops that start from an enclosing loop's index, or that index + 1.
static long long pairs(topstack::GrowBuf<int>& b, int n) {
    long long s = 0;
    for (int i = 0; i < n; ++i) {
        for (int j = i + 1; j < n; ++j) {
            if (i < b.size() && j < b.size()) s = s + b[i] * b[j];
        }
        for (int k = i; k < n; ++k) {
            if (k < b.size()) s = s + b[k];
        }
    }
    return s;
}

void run(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < 6; ++i) {
        if (!b.push(i + 1)) return;
    }
    long long s = pairs(b, n % 10);
    std::cout << s << "\n";
}
