// V98: i * i <= n gives i <= sqrt(n)
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
static bool prime(int n) {
    if (n % 2 == 0 || n % 3 == 0) return false;
    int i = 5;
    while (i * i <= n) { if (n % i == 0 || n % (i + 2) == 0) return false; i += 6; }
    return true;
}
void root(int n) {
    if (n < 2 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int k = 0; k < n; ++k) { if (!a.push(k)) return; }
    bool p = prime(n);
    int m = n; int q = 2;
    while (q * q <= m) { while (m % q == 0) { m /= q; } q++; }
    std::cout << p << m;
}
int main() { root(9); return 0; }
