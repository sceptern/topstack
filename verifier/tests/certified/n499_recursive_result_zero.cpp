// V98: gcd(0, 0) is 0
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
static int gcd(int a, int b) { if (b == 0) { return a; } return gcd(b, a % b); }
void root(int n) {
    if (n < 2 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int k = 0; k < n; ++k) { if (!a.push(k)) return; }
    int d = gcd(a[0] - a[0], n - n); int q = n / d;
    std::cout << q;
}
int main() { root(9); return 0; }
