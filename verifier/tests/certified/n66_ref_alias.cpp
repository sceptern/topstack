#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// Found by the V10 differential test (present since V7): the same variable passed to two
// int& parameters. The checker keeps a counting loop's bound unchanged by name, but `m`
// is `n` here, so each pass moves the bound. C++ re-tests k < n on every pass, while the
// Goose mirror's `for k in 0..n` reads the bound once, so Goose proved b[k] in bounds for
// the first n only. The loop runs past the end of b. Now rejected: arguments passed by
// reference must not overlap.
bool fill(topstack::GrowBuf<int>& b, int& n, int& m) {
    if (n < b.size()) {
        for (int k = 0; k < n; k++) {
            b[k] = 1;
            m = m + 1;
        }
    }
    return true;
}

void alias(int a) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < 10; i++) {
        if (!b.push(0)) return;
    }
    int x = 3;
    if (a > 0) {
        if (!fill(b, x, x)) return;
    }
}
