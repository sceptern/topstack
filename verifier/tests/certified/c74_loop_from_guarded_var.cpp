#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V33: a loop may start from a parameter once the code has tested it is not negative.
static long long tail_sum(topstack::GrowBuf<int>& b, int lo, int hi) {
    long long s = 0;
    if (lo >= 0) {
        for (int k = lo; k < hi; ++k) {
            if (k < b.size()) s = s + b[k];
        }
    }
    if (lo > 0) {
        for (int k = lo; k < hi; ++k) s = s + 1;
    }
    return s;
}

void run(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < 10; ++i) {
        if (!b.push(i)) return;
    }
    long long s = tail_sum(b, n % 5, 8);
    long long t = tail_sum(b, n % 5 - 3, 4);
    std::cout << s << " " << t << "\n";
}
