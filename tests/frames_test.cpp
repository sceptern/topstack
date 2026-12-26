// What tasks make stays for the caller: whole trees, freed by the caller's Scope, destructors and all, in every nesting of Scopes and calls.
#include <topstack/heap_pool.hpp>
#include <topstack/parallel.hpp>
#include <topstack/ref.hpp>
#include <topstack/ref16.hpp>
#include <topstack/scratch.hpp>

#include <sys/wait.h>
#include <unistd.h>
#include <atomic>
#include <chrono>
#include <csignal>
#include <cstdint>
#include <cstdio>
#include <string>
#include <thread>
#include <vector>

static std::atomic<int> failures{0};
#define CHECK(c) do { if (!(c)) { std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c); ++failures; } } while (0)
struct Node { long long v = 0; Node* l = nullptr; Node* r = nullptr; };
static Node* build(int d, long long v) { Node* n = topstack::make<Node>(Node{v, nullptr, nullptr}); if (!n) std::abort(); if (d) { n->l = build(d - 1, v * 2); n->r = build(d - 1, v * 2 + 1); } return n; }
static long long sum(const Node* n) { return n ? n->v + sum(n->l) + sum(n->r) : 0; }
static long long full(int d, long long v) { return d ? v + full(d - 1, v * 2) + full(d - 1, v * 2 + 1) : v; }
struct Near { int v = 0; topstack::OptRef<Near> next; };
struct Tiny { int v = 0; topstack::OptRef16<Tiny> next; };
static std::atomic<int> alive{0};
struct Loud { std::string text; Loud* before = nullptr; explicit Loud(std::size_t n) : text(n, 'x') { ++alive; } ~Loud() { --alive; } };

static void trees(std::size_t n, int d) {
    topstack::Scope s;
    Node* older = build(3, 1);
    topstack::GrowBuf<Node*> t;
    for (std::size_t i = 0; i < n; ++i) if (!t.push(nullptr)) std::abort();
    for (int round = 0; round < 3; ++round) {
        topstack::parallel_for(t, [&](std::size_t i, Node*& slot) {
            Node* n = build(d, (long long)(i % 50) + round);
            { topstack::Scope mine; Node* junk = build(4, 7); CHECK(sum(junk) == full(4, 7)); }        // gone at once
            if (i % 2) n->l->l->l = older;                                     // to something from before the call
            slot = n;
        });
        for (std::size_t i = 0; i < n; ++i) { if (i % 2) { CHECK(sum(t[i]->l->l->l) == full(3, 1)); t[i]->l->l->l = nullptr; } }
        long long a = topstack::parallel_sum(n, [&](std::size_t i) { return sum(t[i]); }), b = 0;
        for (std::size_t i = 0; i < n; ++i) b += sum(t[i]);
        CHECK(a == b);
        if (n && d > 3) CHECK(sum(t[0]) == full(d, round));
    }
}

// Lists with small links, inside one task's frame; objects with destructors; nothing left after the Scope.
static void kinds() {
    topstack::GrowBuf<Loud*> kept;
    {
        topstack::Scope s;
        topstack::GrowBuf<Near*> a; topstack::GrowBuf<Tiny*> b; topstack::GrowBuf<Loud*> c;
        for (int i = 0; i < 500; ++i) if (!a.push(nullptr) || !b.push(nullptr) || !c.push(nullptr)) std::abort();
        topstack::parallel_for(a, [&](std::size_t i, Near*& slot) { Near* h = nullptr; for (int k = 0; k < 30; ++k) { Near* n = topstack::make<Near>(); n->v = int(i) + k; n->next = h; h = n; } slot = h; });
        topstack::parallel_for(b, [&](std::size_t i, Tiny*& slot) { Tiny* h = nullptr; for (int k = 0; k < 30; ++k) { Tiny* n = topstack::make<Tiny>(); n->v = int(i) + k; n->next = h; h = n; } slot = h; });
        topstack::parallel_for(c, [&](std::size_t i, Loud*& slot) { slot = topstack::make<Loud>(i % 60); slot->before = topstack::make<Loud>(40); { topstack::Scope mine; Loud* t = topstack::make<Loud>(50); CHECK(t->text.size() == 50); } });
        CHECK(alive == 1000);
        for (int i = 0; i < 500; ++i) {
            int x = 0, y = 0;
            for (Near* n = a[i]; n; n = n->next ? n->next.get() : nullptr) x += n->v;
            for (Tiny* n = b[i]; n; n = n->next ? n->next.get() : nullptr) y += n->v;
            CHECK(x == 30 * i + 435 && y == x);
            CHECK(c[i]->text.size() == std::size_t(i % 60) && c[i]->before->text.size() == 40);
        }
        {
            topstack::Scope inner;                                             // a call in an inner Scope: its frames end first
            topstack::parallel_for(c, [&](std::size_t i, Loud*& slot) { Loud* n = topstack::make<Loud>(i % 7); n->before = slot; slot = n; });
            CHECK(alive == 1500);
            for (int i = 0; i < 500; ++i) c[i] = c[i]->before;
        }
        CHECK(alive == 1000);
        for (int i = 0; i < 500; ++i) CHECK(c[i]->text.size() == std::size_t(i % 60));
    }
    CHECK(alive == 0);
}

// Requests that build: each adds a node to one of the shared lists, in the order of the requests.
struct Item { int key = 0; Item* next = nullptr; };
static void index() {
    topstack::Scope s;
    topstack::GrowBuf<Item*> bucket;
    for (int i = 0; i < 97; ++i) if (!bucket.push(nullptr)) std::abort();
    topstack::update_all(bucket, 20000, [&](std::size_t i, topstack::Changes<int>& change) { change(i % 97, int(i)); },
        [](Item*& head, int key) { Item* n = topstack::make<Item>(Item{key, head}); if (!n) std::abort(); head = n; }, 3000);
    int n = 0;
    for (int i = 0; i < 97; ++i) { int last = 1 << 30; for (Item* p = bucket[i]; p; p = p->next, ++n) { CHECK(p->key % 97 == i && p->key < last); last = p->key; } }
    CHECK(n == 20000);
}

// Keeping an object with a GrowBuf in it stops the program: its buffer belongs to the worker.
struct Holds { topstack::GrowBuf<int> b; };
static void guard() {
    if (const pid_t p = ::fork()) { int st = 0; ::waitpid(p, &st, 0); CHECK(WIFSIGNALED(st) && WTERMSIG(st) == SIGABRT); return; }
    if (!std::freopen("/dev/null", "w", stderr)) std::_Exit(1);
    topstack::set_parallel_threads(3);
    topstack::GrowBuf<Holds*> a; for (int i = 0; i < 30; ++i) if (!a.push(nullptr)) std::_Exit(1);
    topstack::parallel_for(a, [](std::size_t i, Holds*& x) { std::this_thread::sleep_for(std::chrono::milliseconds(1)); x = topstack::make<Holds>(); if (!x->b.push(int(i))) std::abort(); });
    std::_Exit(0);
}

int main() {
    guard();
    for (unsigned t : {4u, 1u, 2u, 7u, 3u}) {
        topstack::set_parallel_threads(t);
        trees(0, 4); trees(1, 4); trees(300, 6); trees(2000, 3);
        kinds(); index();
        // Many calls in one Scope, and many Scopes: memory is used again.
        for (int k = 0; k < 40; ++k) { topstack::Scope s; topstack::GrowBuf<Node*> a; for (int i = 0; i < 64; ++i) if (!a.push(nullptr)) return 1;
            for (int j = 0; j < 10; ++j) topstack::parallel_for(a, [&](std::size_t i, Node*& x) { x = build(4, (long long)i); });
            CHECK(sum(a[63]) == full(4, 63)); }
    }
    topstack::set_parallel_threads(4);
    // Callers on several threads, each with frames of its own, that end while the program goes on; one keeps things to its very end.
    std::vector<std::thread> w;
    for (int k = 0; k < 6; ++k) w.emplace_back([k] { for (int r = 0; r < 10; ++r) { trees(100, 4); index(); }
        if (k % 2) { topstack::GrowBuf<Loud*> a; for (int i = 0; i < 100; ++i) if (!a.push(nullptr)) std::abort(); topstack::parallel_for(a, [](std::size_t i, Loud*& x) { x = topstack::make<Loud>(i); }); CHECK(a[99]->text.size() == 99); } });
    for (auto& t : w) t.join();
    CHECK(alive == 0);
    // And the main thread, with no Scope: until the program ends.
    topstack::GrowBuf<Loud*> a;
    for (int i = 0; i < 100; ++i) if (!a.push(nullptr)) return 1;
    topstack::parallel_for(a, [](std::size_t i, Loud*& x) { x = topstack::make<Loud>(i); });
    CHECK(a[50]->text.size() == 50);
    std::printf(failures ? "frames_test FAILED\n" : "frames_test passed\n");
    return failures != 0;
}
