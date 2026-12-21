#include <iostream>
#include <topstack/fail.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V36: fail from deep inside a recursive function; catch_from inside a function that may
// itself fail catches only what comes from its own call.
static int down(int n, int bad) {
    if (n == bad) topstack::fail(n);
    if (n <= 0) return 0;
    int r = down(n - 1, bad);
    return r + n;
}

static int both(int n, int bad) {
    auto inner = topstack::catch_from<int>(down, n, bad);
    if (inner.failed && inner.error > 5) topstack::fail(inner.error + 1000);
    return inner.value + inner.error;
}

void run(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; ++i) {
        auto r = topstack::catch_from<int>(both, i, 7);
        int v = r.value;
        if (r.failed) v = r.error;
        if (!b.push(v)) return;
    }
    int t = 0;
    for (int x : b) t = t * 3 + x;
    std::cout << t << "\n";
}
