// Goose's sexp benchmark (bench/goose/sexp.goose) on an arena (arena.h): generate an
// s-expression text, parse it into a tree, walk it. The nodes are those of
// sexp_topstack.cpp with 8-byte pointers: each only as big as its kind needs, a
// symbol's text copied inline right after its node, first-child / previous-sibling
// links. A list's node is allocated before its children, as in Goose's idiomatic C++
// version (sexp.cpp, VARIANT 0). The text and the list of roots are std containers,
// the same for every arena.
#include "bench.h"
#include "arena.h"
#include <cstring>
#include <string>
#include <vector>

#ifndef DEPTH
#define DEPTH 4
#endif
static const int PASSES = 4;

struct Node { uint8_t kind; };                                    // 0 sym, 1 num, 2 list
struct Sym  : Node { uint8_t len; Node* next; };                  // then `len` bytes of text
struct Num  : Node { int32_t v; Node* next; };
struct List : Node { Node* first; Node* next; };
static const char* name_of(const Sym* s) { return reinterpret_cast<const char*>(s + 1); }

static std::string text;
static size_t pos = 0;
static long long nodes = 0;

// --- generation (as in sexp.cpp) ----------------------------------------------

static void emit_sym(uint64_t seed) {
    uint64_t r = seed;
    long long n = 3 + (long long)xs_mod(r, 12);
    for (long long i = 0; i < n; i++) { r = xs_next(r); text.push_back((char)('a' + xs_mod(r, 26))); }
}
static void emit_num(long long v) {
    if (v == 0) { text.push_back('0'); return; }
    char tmp[24];
    int k = 0;
    while (v > 0) { tmp[k++] = (char)('0' + v % 10); v /= 10; }
    while (k > 0) text.push_back(tmp[--k]);
}
static uint64_t gen(int depth, uint64_t seed) {
    uint64_t r = xs_next(seed);
    if (depth == 0 || xs_mod(r, 4) == 0) {
        if (xs_mod(r >> 8, 2) == 0) emit_sym(r);
        else emit_num((long long)xs_mod(r >> 16, 100000));
        text.push_back(' ');
        return r;
    }
    text.push_back('(');
    long long kids = 2 + (long long)xs_mod(r >> 24, 4);
    for (long long k = 0; k < kids; k++) r = gen(depth - 1, r);
    text.push_back(')');
    text.push_back(' ');
    return r;
}

// --- parsing -----------------------------------------------------------------

static void skip_space() { while (pos < text.size() && text[pos] == ' ') pos++; }

static Node* parse_node(Node* prev) {
    skip_space();
    nodes++;
    char c = text[pos];
    if (c == '(') {
        pos++;
        List* n = arena::make<List>(Node{2}, nullptr, prev);
        Node* chain = nullptr;
        for (;;) {
            skip_space();
            if (text[pos] == ')') { pos++; break; }
            chain = parse_node(chain);
        }
        n->first = chain;
        return n;
    }
    size_t start = pos;
    if (c >= '0' && c <= '9') {
        long long v = 0;
        while (pos < text.size() && text[pos] >= '0' && text[pos] <= '9') { v = v * 10 + (text[pos] - '0'); pos++; }
        return arena::make<Num>(Node{1}, (int32_t)v, prev);
    }
    while (pos < text.size() && text[pos] != ' ' && text[pos] != '(' && text[pos] != ')') pos++;
    size_t len = pos - start;
    Sym* n = arena::make_extra<Sym>(len, Node{0}, (uint8_t)len, prev);
    std::memcpy(const_cast<char*>(name_of(n)), text.data() + start, len);
    return n;
}

// --- walking -----------------------------------------------------------------

static Node* next_of(const Node* n) {
    switch (n->kind) {
        case 0: return static_cast<const Sym*>(n)->next;
        case 1: return static_cast<const Num*>(n)->next;
        default: return static_cast<const List*>(n)->next;
    }
}
static long long walk(const Node* n, long long p);
static long long walk_chain(const Node* c, long long p) { return c ? walk(c, p) + walk_chain(next_of(c), p) : 0; }
static long long walk(const Node* n, long long p) {
    switch (n->kind) {
        case 0: { auto* y = static_cast<const Sym*>(n); return (long long)y->len + (unsigned char)name_of(y)[0] + p; }
        case 1: return static_cast<const Num*>(n)->v ^ p;
        default: return 1 + walk_chain(static_cast<const List*>(n)->first, p);
    }
}

int main() {
    arena::init();
    uint64_t seed = 12345;
    for (long long i = 0; i < BENCH_N; i++) seed = gen(DEPTH, seed);
    std::vector<Node*> roots;
    for (;;) {
        skip_space();
        if (pos >= text.size()) break;
        roots.push_back(parse_node(nullptr));
    }
    long long total = 0;
    for (long long p = 0; p < PASSES; p++)
        for (Node* r : roots) total += walk(r, p);
    emit((long long)text.size());
    emit(nodes);
    emit((long long)roots.size());
    emit(0);
    emit(total);
    return 0;
}
