// V98: refused before for its form (V98 reads these loops and names); safe, since size() is unsigned.
#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// Was, V33: a loop whose body writes its index gives no index fact to inner loops.
static long long f(topstack::GrowBuf<int>& b, int n) {
    long long s = 0;
    for (int i = 0; i < n; ++i) {
        for (int k = i; k < n; ++k) {
            if (k < b.size()) s = s + b[k];
        }
        i = i - 3;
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
