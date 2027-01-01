// V105: a divisor that is a cast of a counter, and `!(n % p)`, where the test belongs in front of the `!`
#include <iostream>
#include <cstdlib>
#include <cmath>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
static unsigned steps(unsigned n) {
    int f = 2; unsigned r = 0;
    while (true) {
        if (!(n % static_cast<unsigned int>(f))) {
            r = r + 1;
            n /= static_cast<unsigned int>(f);
            if (n == 1) return r;
        } else f++;
    }
    return 0;
}
static int digits(topstack::GrowBuf<int>& a, int n, int p) {       // in the condition it is not enough, before the if it is
    int r = 0;
    for (int i = 0; i < n; i++) {
        int t = 0;
        t = static_cast<int>(std::pow(static_cast<double>(10), static_cast<double>(i)));
        if ((a[i] % (10 * t)) / t == p) { r++; }
    }
    return r;
}
void topstack_main() {
    topstack::Scope scope;
    topstack::GrowBuf<int> b;
    if (!b.push(7)) std::abort();
    std::cout << steps(12) << " " << digits(b, 1, 7) << "\n";
}
int main() { topstack_main(); return 0; }
