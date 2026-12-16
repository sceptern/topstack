// V24: fixed-size local arrays. `T a[N] = {...};` is N elements made at once (the rest
// zero), never grown or shrunk; an index is proved in range against N.
#include <topstack/grow_buf.hpp>

void arrays_demo(int n, int k) {
    topstack::GrowBuf<int> b;
    if (!b.push(n)) return;
    int a[8] = {};
    long long w[4] = {1, 2};
    int primes[5] = {2, 3, 5, 7, 11};
    for (int i = 0; i < 8; i++) {
        a[i] = i * k;
    }
    int s = 0;
    for (int p : primes) s = s + p;
    if (n >= 0 && n < 8) {
        a[n] = a[n] + s;
        b[0] = a[n];
    }
    if (k >= 0 && k < 4) {
        w[k] = w[k] + w[0];
    }
}
