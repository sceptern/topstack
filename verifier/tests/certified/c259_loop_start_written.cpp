// V98: refused before for its form (V98 reads these loops and names); safe, since size() is unsigned.
#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// Was, V33: the start variable is written inside the loop's own body.
static long long f(topstack::GrowBuf<int>& b, int lo, int hi) {
    long long s = 0;
    if (lo >= 0) {
        for (int k = lo; k < hi; ++k) {
            if (k < b.size()) s = s + b[k];
            lo = lo + 1;
        }
    }
    return s;
}

void run(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < 10; ++i) {
        if (!b.push(i)) return;
    }
    long long s = f(b, n % 3, 8);
    std::cout << s << "\n";
}
