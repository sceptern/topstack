// Goose's calc benchmark (bench/goose/calc.goose) with topstack: many small parses,
// a quarter of them malformed. Each input's tree is built inside a Scope on the
// thread's plain stack and freed by the Scope's rewind when the input is done,
// whichever way it ends, with no per-node free. Nodes are only as big as their kind
// needs, linked by 2-byte Ref16s (a tree here is small, so every link is near):
// a number 5 bytes, a negation or parenthesis 3, a binary operator 6.
// The same as calc_topstack.cpp, but errors leave the recursion in one step with
// topstack::fail / catch_from (fail.hpp), like Goose's `return ... from`: every parse
// function returns its node directly, and nothing checks a code after each call.
#include "bench.h"
#include <topstack/ref16.hpp>
#include <topstack/fail.hpp>

#include <string>

using topstack::Packed;
using topstack::Ref16;

static const int E_EOF = 1;
static const int E_PAREN = 2;
static const int E_TOKEN = 3;
static const int E_DIV0 = 4;

static std::string text;                   // Reused across inputs: it is the input, not the subject.
static size_t pos = 0;
static long long nodes = 0;                // Every node ever built, bad inputs included.

// --- generation (as in calc.cpp) ----------------------------------------------

static void emit_num(long long v) {
    if (v >= 10) text.push_back((char)('0' + v / 10));
    text.push_back((char)('0' + v % 10));
}

static uint64_t gen(long long depth, uint64_t seed) {
    uint64_t r = xs_next(seed);
    long long k = (long long)xs_mod(r, 8);
    if (depth == 0 || k == 0) { emit_num(1 + (long long)xs_mod(r >> 8, 99)); return r; }
    if (k == 1) { text.push_back('-'); return gen(depth - 1, r); }
    if (k == 2) {
        text.push_back('(');
        r = gen(depth - 1, r);
        text.push_back(')');
        return r;
    }
    r = gen(depth - 1, r);
    long long op = (long long)xs_mod(r >> 16, 4);
    text.push_back(' ');
    text.push_back(op == 0 ? '+' : op == 1 ? '-' : op == 2 ? '*' : '/');
    text.push_back(' ');
    return gen(depth - 1, xs_next(r));
}

static void corrupt(uint64_t seed) {
    long long kind = (long long)xs_mod(seed, 16);
    if (kind == 0) {
        size_t i = text.size();
        while (i > 0) {
            i--;
            if (text[i] == ')') { text[i] = ' '; return; }
        }
        text[0] = '#';
        return;
    }
    if (kind == 1) { text[(size_t)xs_mod(seed >> 8, (uint64_t)text.size())] = '#'; return; }
    if (kind == 2) { text.resize(text.size() / 2); return; }
    if (kind == 3) { text += " / 0"; }
}

static void skip() { while (pos < text.size() && text[pos] == ' ') pos++; }

// --- the tree ----------------------------------------------------------------

struct Expr { uint8_t kind; };                                  // 0 Num, 1 Neg, 2 Paren, 3 Bin
struct Num : Expr { Packed<int32_t> v; };
struct One : Expr { Ref16<Expr> of; };                          // Neg and Paren
struct Bin : Expr { char op; Ref16<Expr> l, r; };
static_assert(sizeof(Num) == 5 && sizeof(One) == 3 && sizeof(Bin) == 6);

[[noreturn]] static void error(int e) { topstack::fail(e); }

static Expr* parse_expr();

static Expr* parse_factor() {
    skip();
    if (pos >= text.size()) error(E_EOF);
    char c = text[pos];
    if (c >= '0' && c <= '9') {
        int64_t v = 0;
        while (pos < text.size() && text[pos] >= '0' && text[pos] <= '9') { v = v * 10 + (text[pos] - '0'); pos++; }
        nodes++;
        return topstack::make<Num>(Expr{0}, (int32_t)v);
    }
    if (c == '-') {
        pos++;
        Expr* f = parse_factor();
        nodes++;
        return topstack::make<One>(Expr{1}, f);
    }
    if (c != '(') error(E_TOKEN);
    pos++;
    Expr* inner = parse_expr();
    skip();
    if (pos >= text.size() || text[pos] != ')') error(E_PAREN);
    pos++;
    nodes++;
    return topstack::make<One>(Expr{2}, inner);
}

static Expr* parse_term() {
    Expr* lhs = parse_factor();
    for (;;) {
        skip();
        if (pos >= text.size() || (text[pos] != '*' && text[pos] != '/')) break;
        char op = text[pos];
        pos++;
        Expr* rhs = parse_factor();
        nodes++;
        lhs = topstack::make<Bin>(Expr{3}, op, lhs, rhs);
    }
    return lhs;
}

static Expr* parse_expr() {
    Expr* lhs = parse_term();
    for (;;) {
        skip();
        if (pos >= text.size() || (text[pos] != '+' && text[pos] != '-')) break;
        char op = text[pos];
        pos++;
        Expr* rhs = parse_term();
        nodes++;
        lhs = topstack::make<Bin>(Expr{3}, op, lhs, rhs);
    }
    return lhs;
}

// Unsigned, so overflow wraps identically in every language.
static uint64_t eval(const Expr* e) {
    switch (e->kind) {
    case 0: return (uint64_t)(int64_t)(int32_t)static_cast<const Num*>(e)->v;
    case 1: return 0ull - eval(static_cast<const One*>(e)->of.get());
    case 2: return eval(static_cast<const One*>(e)->of.get());
    default: {
        const Bin* b = static_cast<const Bin*>(e);
        uint64_t x = eval(b->l.get());
        uint64_t y = eval(b->r.get());
        if (b->op == '+') return x + y;
        if (b->op == '-') return x - y;
        if (b->op == '*') return x * y;
        if (y == 0) error(E_DIV0);
        return x / y;
    }
    }
}

static uint64_t parse_and_eval() {
    pos = 0;
    Expr* root = parse_expr();
    skip();
    if (pos != text.size()) error(E_TOKEN);
    return eval(root);
}

// One input: its tree lives in this Scope and is freed when the function returns.
// A fail() anywhere in parse_and_eval comes back here as r.error.
static int run_one(uint64_t& out) {
    topstack::Scope scope;
    auto r = topstack::catch_from<int>(parse_and_eval);
    if (r.failed) return r.error;
    out = r.value;
    return 0;
}

int main() {
    uint64_t seed = 12345;
    long long ok = 0, chars = 0;
    long long errs[5] = { 0, 0, 0, 0, 0 };
    uint64_t sum = 0;
    for (long long i = 0; i < BENCH_N; i++) {
        seed = xs_next(seed);
        text.clear();
        long long depth = 3 + (long long)xs_mod(seed, 4);
        uint64_t s = gen(depth, seed >> 8);
        corrupt(s);
        chars += (long long)text.size();
        uint64_t v = 0;
        int err = run_one(v);
        if (err == 0) { ok++; sum = sum * 31 + v; } else { errs[err] += 1; }
    }
    emit(chars);
    emit(nodes);
    emit(ok);
    emit(errs[E_EOF]);
    emit(errs[E_PAREN]);
    emit(errs[E_TOKEN]);
    emit(errs[E_DIV0]);
    emit_u(sum);
    return 0;
}
