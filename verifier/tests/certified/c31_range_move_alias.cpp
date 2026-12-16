#include <cstdio>
#include <utility>
#include <topstack/grow_buf.hpp>

// V21: range for, moving a buffer, references to locals.
void sums(int n) {
    topstack::GrowBuf<int> xs;
    for (int i = 0; i < n; i++) {
        if (!xs.push(i * 3)) return;
    }
    int total = 0;
    for (int x : xs) {
        total = total + x;
    }
    long long big = 0;
    for (const int& x : xs) {
        if (x > 10) continue;
        big = big + x;
    }
    topstack::GrowBuf<int> moved = std::move(xs);
    int& t = total;
    t = t + 1;
    int count = 0;
    for (auto v : moved) {
        if (v == 9) break;
        count = count + 1;
    }
    std::printf("%d %lld %d\n", total, big, count);
}
