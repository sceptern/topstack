#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// Calls inside expressions, to pure functions: by-value int/char parameters, an int or
// char result, no while loops and no ordinary code. Such a call can be hoisted before its
// statement without changing what the statement does.
static int sq(int x) {
    return x * x;
}

static int clamp(int x, int lo, int hi) {
    int r = x;
    if (r < lo) {
        r = lo;
    }
    if (r > hi) {
        r = hi;
    }
    return r;
}

static char digit(int d) {
    const char digits[] = "0123456789";
    char c = 'x';
    for (int k = 0; k < 10; k++) {
        if (k == d && k < sizeof(digits)) {
            c = digits[k];
        }
    }
    return c;
}

static int sum_sq(int a, int b) {
    return sq(a) + sq(b);
}

void calls(int n) {
    topstack::GrowBuf<int> b;
    topstack::GrowBuf<char> text;
    for (int i = 0; i < n; i++) {
        if (!b.push(sq(i) + 1)) return;
        if (!text.push(digit(clamp(i, 0, 9)))) return;
    }
    int j = clamp(n - 1, 0, 1000);
    if (sq(2) > 3 && j < b.size()) {
        b[j] = sum_sq(j, 2);
    }
    int k = clamp(sq(n), 0, 50) / 2;
}
