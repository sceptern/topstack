// V98: what a recursive function returns: a divisor above 0, a place in the buffer
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
static int gcd(int a, int b) { if (b == 0) { return a; } return gcd(b, a % b); }
static int least(topstack::GrowBuf<int>& a, int p) {
    if (p + 1 >= a.size()) { return p; }
    int r = least(a, p + 1);
    if (a[p] < a[r]) { r = p; }
    return r;
}
void root(int n) {
    if (n < 2 || n > 1000) return;
    topstack::GrowBuf<int> a;
    for (int k = 0; k < n; ++k) { if (!a.push(k)) return; }
    int d = gcd(n, 12); int q = n / d;
    int m = least(a, 0); int v = a[m];
    std::cout << q << v;
}
int main() { root(9); return 0; }
