#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// V14: functions that call each other (a recursive-descent evaluator, even/odd), and a
// method that calls itself on this.

// A recursive-descent evaluator over a token buffer: expr := term ('+' term)*,
// term := atom ('*' atom)*, atom := digit | '(' expr ')'. pos is shared by reference.
static int expr(topstack::GrowBuf<int>& toks, int& pos, int depth);

static int atom(topstack::GrowBuf<int>& toks, int& pos, int depth) {
    if (depth > 50) return 0;
    int p = pos;
    int t = 0;
    if (p >= 0 && p < toks.size()) {
        t = toks[p];
    } else {
        return 0;
    }
    pos = pos + 1;
    if (t == -1) {
        int v = expr(toks, pos, depth + 1);
        pos = pos + 1;
        return v;
    }
    return t;
}

static int term(topstack::GrowBuf<int>& toks, int& pos, int depth) {
    int v = atom(toks, pos, depth);
    for (int i = 0; i < 100; i++) {
        int p = pos;
        if (p >= 0 && p < toks.size()) {
            if (toks[p] != -3) return v;
        } else {
            return v;
        }
        pos = pos + 1;
        int w = atom(toks, pos, depth);
        v = v * w;
    }
    return v;
}

static int expr(topstack::GrowBuf<int>& toks, int& pos, int depth) {
    int v = term(toks, pos, depth);
    for (int i = 0; i < 100; i++) {
        int p = pos;
        if (p >= 0 && p < toks.size()) {
            if (toks[p] != -2) return v;
        } else {
            return v;
        }
        pos = pos + 1;
        int w = term(toks, pos, depth);
        v = v + w;
    }
    return v;
}

namespace {
struct Tree {
    int depth = 0;
    int count(int d) {
        if (d <= 0) return 1;
        int a = count(d - 1);
        int b = count(d - 2);
        return a + b;
    }
};
}

static bool is_even(int n);
static bool is_odd(int n) {
    if (n == 0) return false;
    bool e = is_even(n - 1);
    return e;
}
static bool is_even(int n) {
    if (n == 0) return true;
    bool o = is_odd(n - 1);
    return o;
}

void run(int n) {
    topstack::GrowBuf<int> toks;
    // 2 * ( 3 + 4 ) + 5   with -1 = '(', -2 = '+', -3 = '*', -4 = ')'
    if (!toks.push(2)) return;
    if (!toks.push(-3)) return;
    if (!toks.push(-1)) return;
    if (!toks.push(3)) return;
    if (!toks.push(-2)) return;
    if (!toks.push(4)) return;
    if (!toks.push(-4)) return;
    if (!toks.push(-2)) return;
    if (!toks.push(5)) return;
    int pos = 0;
    int v = expr(toks, pos, 0);
    Tree t;
    int c = t.count(n % 12);
    int k = n % 40;
    bool ev = is_even(k);
    std::cout << v << " " << c << " " << ev << "\n";
}
