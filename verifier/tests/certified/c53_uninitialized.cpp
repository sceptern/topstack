#include <topstack/grow_buf.hpp>
#include <iostream>
// V25: T x; with no initializer, assigned on every path before it is read.
static int sign_of(int v) {
    int s;
    if (v < 0) {
        s = -1;
    } else if (v == 0) {
        s = 0;
    } else {
        s = 1;
    }
    return s;
}
void run(int n) {
    topstack::GrowBuf<int> b;
    int count;
    count = 0;
    for (int k = 0; k < n; k++) {
        if (!b.push(sign_of(k - 2))) return;
        count += 1;
    }
    long long total;
    if (count > 2) total = 10; else total = 20;
    int x;
    if (!(std::cin >> x)) return;
    std::cout << count << " " << total << " " << x << "\n";
}
