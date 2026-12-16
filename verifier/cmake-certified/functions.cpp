#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V14: functions. Early returns anywhere, bool predicates, plain structs passed and
// returned by value, functions calling each other (a small JSON-like nesting checker),
// and a method calling itself on this. Built with -fstack-clash-protection (recursion).

struct Span {
    int start = 0;
    int len = 0;
};

// The longest run of equal values, returned by value.
static Span longest_run(topstack::GrowBuf<int>& b) {
    Span best{0, 0};
    if (b.size() == 0) return best;
    Span cur{0, 1};
    for (int k = 0; k < 100000; k++) {
        int i = k + 1;
        if (!(i < b.size())) break;
        if (b[i] == b[k]) {
            cur.len = cur.len + 1;
        } else {
            cur.start = i;
            cur.len = 1;
        }
        if (cur.len > best.len) best = cur;
    }
    return best;
}

// A struct by value in, a struct by value out.
static Span widen(Span s, int by) {
    if (by <= 0) return s;
    Span w = s;
    w.start = w.start - by;
    w.len = w.len + 2 * by;
    if (w.start < 0) {
        w.len = w.len + w.start;
        w.start = 0;
    }
    return w;
}

static bool is_prime(int n) {
    if (n < 2) return false;
    for (int d = 0; d < 50000; d++) {
        int k = d + 2;
        if (k * k > n) return true;
        if (k > 0) {
            if (n % k == 0) return false;
        }
    }
    return true;
}

// Nesting checker: '[' = 1, ']' = 2, '{' = 3, '}' = 4, anything else = an atom.
// value := atom | list | object; list := '[' value* ']'; object := '{' value* '}'.
// Returns false on a mismatch; pos moves past what was read.
static bool value(topstack::GrowBuf<int>& t, int& pos, int depth);

static bool group(topstack::GrowBuf<int>& t, int& pos, int depth) {
    int p = pos;
    if (!(p >= 0 && p < t.size())) return false;
    int open = t[p];
    int close = open + 1;
    pos = pos + 1;
    for (int i = 0; i < 10000; i++) {
        int q = pos;
        if (!(q >= 0 && q < t.size())) return false;
        if (t[q] == close) {
            pos = pos + 1;
            return true;
        }
        if (t[q] == 2 || t[q] == 4) return false;
        bool ok = value(t, pos, depth + 1);
        if (!ok) return false;
    }
    return false;
}

static bool value(topstack::GrowBuf<int>& t, int& pos, int depth) {
    if (depth > 200) return false;
    int p = pos;
    if (!(p >= 0 && p < t.size())) return false;
    if (t[p] == 1 || t[p] == 3) {
        bool g = group(t, pos, depth);
        return g;
    }
    if (t[p] == 2 || t[p] == 4) return false;
    pos = pos + 1;
    return true;
}

// A method that calls itself: the number of moves for an n-disc Tower of Hanoi, counted.
namespace {
struct Hanoi {
    long long moves = 0;
    void solve(int n) {
        if (n <= 0) return;
        solve(n - 1);
        moves = moves + 1;
        solve(n - 1);
    }
};
}

void functions_demo(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; i++) {
        if (!b.push((i / 7) % 3 + (i / 21))) return;
    }
    Span r = longest_run(b);
    Span w = widen(r, 2);
    int primes = 0;
    for (int i = 0; i < n; i++) {
        if (is_prime(i)) primes = primes + 1;
    }
    topstack::GrowBuf<int> doc;
    // [ { a [ a a ] } a [ ] ]
    if (!doc.push(1)) return;
    if (!doc.push(3)) return;
    if (!doc.push(9)) return;
    if (!doc.push(1)) return;
    if (!doc.push(9)) return;
    if (!doc.push(9)) return;
    if (!doc.push(2)) return;
    if (!doc.push(4)) return;
    if (!doc.push(9)) return;
    if (!doc.push(1)) return;
    if (!doc.push(2)) return;
    if (!doc.push(2)) return;
    int pos = 0;
    bool ok = value(doc, pos, 0);
    Hanoi h;
    h.solve(10);
    long long moves = h.moves;
    int rs = r.start;
    int rl = r.len;
    int ws = w.start;
    int we = w.start + w.len;
    std::printf("functions_demo: run at %d len %d, widened %d..%d, %d primes, nesting %s, hanoi %lld\n",
                rs, rl, ws, we, primes, ok ? "ok" : "bad", moves);
}
