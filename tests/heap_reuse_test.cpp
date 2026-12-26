// Deleted slots inside Scopes: random programs that never forget a pointer.
//
// Every pointer to an object of an open Scope is kept, also after heap_delete,
// and after every step each must still find a proper object of its own type:
// the values last written there. A slot may only be handed out again to an
// object of the same type owned by the same Scope, and never while its object
// lives. Memory must stay flat when a Scope makes and deletes for a long time.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <random>
#include <type_traits>
#include <vector>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>

static int failures = 0;
#define CHECK(c) do { if (!(c)) { if (failures++ < 10) std::printf("FAIL %s:%d %s (seed %u, step %d)\n", __FILE__, __LINE__, #c, seed, steps); } } while (0)
static unsigned seed = 0;
static int steps = 0;

struct Small { std::uint64_t a, b; };
struct Node { std::uint64_t a; Node* next; std::uint64_t b; };
struct Big { std::uint64_t a; char pad[5000]; std::uint64_t b; };     // a few in a run, so runs end often
struct Shape { std::uint64_t a, b; Shape(std::uint64_t x, std::uint64_t y) : a(x), b(y) {} virtual int kind() const { return 7; } };
static int alive = 0, reused = 0;
struct Noisy { std::uint64_t a, b; Noisy(std::uint64_t x, std::uint64_t y) : a(x), b(y) { ++alive; } ~Noisy() { --alive; a = b = 0; } };

struct Slot { unsigned depth; bool live; std::uint64_t value; };
template <class T> std::map<T*, Slot>& slots() { static std::map<T*, Slot> m; return m; }

template <class T> T* make(std::uint64_t v) {
    if constexpr (std::is_same_v<T, Node>) return topstack::heap_new<Node>(Node{v, nullptr, ~v});
    else if constexpr (std::is_same_v<T, Big>) { Big* p = topstack::heap_new<Big>(); p->a = v; p->b = ~v; return p; }
    else if constexpr (std::is_same_v<T, Small>) return topstack::heap_new<Small>(Small{v, ~v});
    else return topstack::heap_new<T>(v, ~v);
}

template <class T> void check_all() {
    for (auto& [p, s] : slots<T>()) {
        if (!s.live && !std::is_trivially_destructible_v<T>) continue;   // its destructor has run
        CHECK(p->a == s.value && p->b == ~s.value);
        if constexpr (std::is_same_v<T, Shape>) CHECK(p->kind() == 7);
    }
}
template <class T> void add(unsigned depth, std::uint64_t v) {
    auto& m = slots<T>();
    T* p = make<T>(v);
    auto it = m.find(p);
    if (it != m.end()) {
        CHECK(!it->second.live);
        CHECK(it->second.depth == depth);
        ++reused;
    } else {
        auto up = m.upper_bound(p);
        if (up != m.end()) CHECK(p + 1 <= up->first);
        if (up != m.begin()) CHECK(std::prev(up)->first + 1 <= p);
    }
    m[p] = Slot{depth, true, v};
}
template <class T> void remove(std::mt19937& r) {
    auto& m = slots<T>();
    if (m.empty()) return;
    auto it = m.begin();
    std::advance(it, r() % m.size());
    if (!it->second.live) return;
    topstack::heap_delete(it->first);
    it->second.live = false;
}
template <class T> void leave(unsigned depth) {
    auto& m = slots<T>();
    for (auto it = m.begin(); it != m.end();) it = it->second.depth >= depth ? m.erase(it) : std::next(it);
}

static void scope(std::mt19937& r, unsigned depth, int& left);
template <class T> void body(std::mt19937& r, unsigned depth, int& left) {
    switch (r() % 8) {
        case 0: case 1: case 2: add<T>(depth, r()); break;
        case 3: case 4: case 5: remove<T>(r); break;
        case 6: { auto& m = slots<T>(); if (!m.empty()) { auto it = m.begin(); std::advance(it, r() % m.size());   // write through a pointer, leftover or not
                  if (it->second.live || std::is_trivially_destructible_v<T>) { std::uint64_t v = r(); it->first->a = v; it->first->b = ~v; it->second.value = v; } } break; }
        default: if (depth < 6 && r() % 3 == 0) scope(r, depth + 1, left);
    }
}
static void scope(std::mt19937& r, unsigned depth, int& left) {
    {
        topstack::Scope s;
        for (int n = int(r() % 120); n > 0 && left > 0; --n, --left) {
            ++steps;
            switch (r() % 5) {
                case 0: body<Small>(r, depth, left); break;
                case 1: body<Node>(r, depth, left); break;
                case 2: body<Big>(r, depth, left); break;
                case 3: body<Shape>(r, depth, left); break;
                default: body<Noisy>(r, depth, left);
            }
            check_all<Small>(); check_all<Node>(); check_all<Big>(); check_all<Shape>(); check_all<Noisy>();
        }
    }
    leave<Small>(depth); leave<Node>(depth); leave<Big>(depth); leave<Shape>(depth); leave<Noisy>(depth);
    int n = 0; for (auto& [p, s] : slots<Noisy>()) n += s.live;
    CHECK(alive == n);
}

int main() {
    for (seed = 1; seed <= 400; ++seed) {
        std::mt19937 r(seed);
        for (int left = 400; left > 0; --left) scope(r, 1, left);
    }
    seed = 0;
    CHECK(reused > 5000);
    // A long-running Scope: a queue that makes one and deletes the oldest, with
    // requests that open a Scope of their own and delete from the outer one.
    {
        topstack::Scope server;
        constexpr int kLive = 1000;
        std::vector<Node*> ring(kLive);
        for (auto& p : ring) p = topstack::heap_new<Node>(Node{1, nullptr, 2});
        const std::size_t before = topstack::heap_resident_bytes(), touched = topstack::heap_hook::touched;
        for (std::uint64_t i = 0; i < 2000000; ++i) {
            Node*& p = ring[i % kLive];
            if (i % 2) {
                topstack::Scope request;
                Node* tmp = topstack::heap_new<Node>(Node{i, nullptr, i});
                topstack::heap_delete(p);
                CHECK(tmp->a == i);
            } else topstack::heap_delete(p);
            p = topstack::heap_new<Node>(Node{i, nullptr, i});
        }
        CHECK(topstack::heap_resident_bytes() <= before + (std::size_t(1) << 20));
        CHECK(topstack::heap_hook::touched <= touched + 2);                      // and no list of marks that grows
    }
    if (failures) { std::printf("heap_reuse_test FAILED (%d)\n", failures); return 1; }
    std::printf("heap_reuse_test passed\n");
}
