#include <iostream>
#include <topstack/fail.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V36: fail sends an error back through two plain functions to catch_from.
static int digit(int c) {
    if (c < 0 || c > 9) topstack::fail(c);
    return c * 2;
}

static int sum3(int a, int b, int c) {
    topstack::Scope s;
    int x = digit(a);
    int y = 0;
    y = digit(b);
    digit(c);
    return x + y + c;
}

void run(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; ++i) {
        auto r = topstack::catch_from<int>(sum3, i, i + 1, i + 2);
        if (r.failed) {
            if (!b.push(100 + r.error)) return;
        } else {
            if (!b.push(r.value)) return;
        }
    }
    int t = 0;
    int k = 9;
    if (k < b.size()) t = b[k];
    std::cout << t << "\n";
}
