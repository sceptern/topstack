// parallel.hpp: every result must be the ordinary loop's, for any number of threads.
#include <topstack/heap_pool.hpp>
#include <topstack/parallel.hpp>
#include <topstack/ref.hpp>

#include <atomic>
#include <cstdint>
#include <cstdio>
#include <thread>
#include <vector>

static std::atomic<int> failures{0};
#define CHECK(c) do { if (!(c)) { std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c); ++failures; } } while (0)

static std::uint64_t mix(std::uint64_t x) { x += 0x9e3779b97f4a7c15; x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9; x = (x ^ (x >> 27)) * 0x94d049bb133111eb; return x ^ (x >> 31); }
static std::uint64_t work(std::uint64_t x, int n) { for (int i = 0; i < n; ++i) x = mix(x); return x; }

template <class T> static void loop(std::size_t n, int cost) {
    topstack::GrowBuf<T> out;
    for (std::size_t i = 0; i < n; ++i) { if (!out.push(T{})) return; }
    for (int round = 0; round < 3; ++round) {
        std::atomic<std::size_t> runs{0};
        topstack::parallel_for(out, [&](std::size_t i, T& slot) { slot = T(slot + T(work(i, cost + int(i % 7) * cost)) + 1); runs.fetch_add(1, std::memory_order_relaxed); });
        CHECK(runs == n);
    }
    bool ok = true;
    for (std::size_t i = 0; i < n; ++i) {
        T want{};                                // the same additions: `3 * w + 3` is rounded once on ARM, where Clang makes it one instruction
        for (int round = 0; round < 3; ++round) want = T(want + T(work(i, cost + int(i % 7) * cost)) + 1);
        ok &= out[i] == want;
    }
    CHECK(ok);
}

struct Node { long long v; topstack::OptRef<Node> l, r; };
static Node* build(int d, long long v) { Node* n = topstack::make<Node>(); n->v = v; if (d) { n->l = build(d - 1, v * 2); n->r = build(d - 1, v * 2 + 1); } return n; }
static long long sum(const Node* n) { return n ? n->v + sum(n->l.get()) + sum(n->r.get()) : 0; }

// Loops one right after another, or after a pause in which the threads fall asleep, with all the work in one place: every element once.
static void one_after_another() {
    bool ok = true;
    for (int round = 0; round < 60; ++round) {
        if (round % 20 == 19) std::this_thread::sleep_for(std::chrono::milliseconds(3));
        const std::size_t n = std::size_t(1) << (round % 15), heavy = mix(std::uint64_t(round)) % n;
        topstack::GrowBuf<std::uint32_t> out;
        for (std::size_t i = 0; i < n; ++i) out.push(0);
        topstack::parallel_for(out, [&](std::size_t i, std::uint32_t& x) {
            std::uint64_t h = i;
            if (i >= heavy && i < heavy + n / 16 + 1) for (int k = 0; k < 300; ++k) h = mix(h);
            x += h == 1 ? 2 : 1;                 // h is never 1 but for i == 1
        });
        for (std::size_t i = 0; i < n; ++i) ok &= out[i] == 1 || (i == 1 && out[i] == 2);
    }
    CHECK(ok);
}

static void trees() {
    topstack::Scope s;
    const Node* shared = build(8, 1);                 // read by every task
    topstack::GrowBuf<long long> out;
    for (int i = 0; i < 300; ++i) { if (!out.push(0)) return; }
    topstack::parallel_for(out, [&](std::size_t i, long long& slot) {
        topstack::Scope mine;
        topstack::GrowBuf<int> scratch;
        for (int k = 0; k < 100; ++k) { if (!scratch.push(k)) return; }
        Node* n = topstack::heap_new<Node>(); n->v = 1;
        slot = sum(build(int(i % 9), 1)) + sum(shared) + long(scratch.size()) + n->v;
    });
    bool ok = true;
    for (int i = 0; i < 300; ++i) ok &= out[i] == sum(build(i % 9, 1)) + sum(shared) + 101;
    CHECK(ok);
}

struct Account { long long balance = 0; std::uint64_t order = 0; int refused = 0; };
struct Move { long long amount; std::uint32_t id; };

// The same in one thread, by the definition: a batch reads, then its changes are made in order.
static void plain(std::vector<Account>& a, std::size_t n, std::size_t batch, int hot) {
    const std::size_t items = a.size();
    for (std::size_t from = 0; from < n; from += batch) {
        std::vector<std::pair<std::size_t, Move>> notes;
        for (std::size_t i = from; i < n && i < from + batch; ++i) {
            const std::uint64_t k = mix(i); const std::size_t j = hot && k % 100 < 90 ? (k >> 8) % (items < 4 ? items : 4) : (k >> 8) % a.size(), to = (k >> 40) % a.size();
            if (a[j].balance >= 0) { notes.push_back({j, {-(long long)(k >> 60), std::uint32_t(i)}}); notes.push_back({to, {(long long)(k >> 61), std::uint32_t(i)}}); }
        }
        for (auto& [j, m] : notes) { Account& x = a[j]; if (x.balance + m.amount < -20) { ++x.refused; continue; } x.balance += m.amount; x.order = mix(x.order ^ m.id); }
    }
}

static void accounts(std::size_t items, std::size_t n, std::size_t batch, int hot) {
    std::vector<Account> want(items);
    plain(want, n, batch, hot);
    topstack::GrowBuf<Account> a;
    for (std::size_t i = 0; i < items; ++i) { if (!a.push(Account{})) return; }
    topstack::update_all(a, n,
        [&](std::size_t i, topstack::Changes<Move>& change) {
            const std::uint64_t k = mix(i); const std::size_t j = hot && k % 100 < 90 ? (k >> 8) % (items < 4 ? items : 4) : (k >> 8) % a.size(), to = (k >> 40) % a.size();
            if (a[j].balance >= 0) { change(j, {-(long long)(k >> 60), std::uint32_t(i)}); change(to, {(long long)(k >> 61), std::uint32_t(i)}); }
        },
        [](Account& x, Move m) { if (x.balance + m.amount < -20) { ++x.refused; return; } x.balance += m.amount; x.order = mix(x.order ^ m.id); }, batch);
    bool ok = true;
    for (std::size_t i = 0; i < items; ++i) ok &= a[i].balance == want[i].balance && a[i].order == want[i].order && a[i].refused == want[i].refused;
    CHECK(ok);
}

static void sums(std::vector<double>& same) {
    for (std::size_t n : {0, 1, 2, 255, 256, 257, 100000}) {
        long long want = 0; unsigned wrap = 0;
        for (std::size_t i = 0; i < n; ++i) { want += (long long)(i * i % 1000); wrap += unsigned(mix(i)); }
        CHECK(topstack::parallel_sum(n, [&](std::size_t i) { return (long long)(i * i % 1000); }) == want);
        CHECK(topstack::parallel_sum(n, [&](std::size_t i) { return unsigned(mix(i)); }) == wrap);
    }
    same.push_back(topstack::parallel_sum(300000, [&](std::size_t i) { return 1.0 / double(i + 1); }));
}

static void inside_each_other() {
    topstack::GrowBuf<long long> out;
    for (int i = 0; i < 64; ++i) { if (!out.push(0)) return; }
    topstack::parallel_for(out, [&](std::size_t i, long long& slot) {
        topstack::GrowBuf<long long> in;
        for (int k = 0; k < 50; ++k) { if (!in.push(0)) return; }
        topstack::parallel_for(in, [&](std::size_t k, long long& s) { s = (long long)(work(k, 50) % 100 + i); });
        slot = topstack::parallel_sum(in.size(), [&](std::size_t k) { return in[k]; });
    });
    bool ok = true;
    for (std::size_t i = 0; i < 64; ++i) { long long want = 0; for (std::size_t k = 0; k < 50; ++k) want += (long long)(work(k, 50) % 100 + i); ok &= out[i] == want; }
    CHECK(ok);
}

// Most changes go to neighbours, which one owner has: with a change that takes long, its work is split. Same result, in the same order.
template <class T>
static void neighbours(std::size_t items, std::size_t n, std::size_t batch, int rounds) {
    topstack::GrowBuf<T> a;
    std::vector<T> b(items);
    for (std::size_t i = 0; i < items; ++i) if (!a.push(T{})) std::abort();
    auto at = [&](std::size_t i) { const std::uint64_t k = mix(i + items); return std::size_t(k % 100 < 90 ? items / 3 + (k >> 32) % (items < 300 ? 3 : 100) : (k >> 32) % items); };
    auto one = [&](T& x, unsigned v) { x.h = work(x.h * 31 + v, rounds); };
    topstack::update_all(a, n, [&](std::size_t i, topstack::Changes<unsigned>& change) { change(at(i), unsigned(i)); }, one, batch);
    for (std::size_t i = 0; i < n; ++i) one(b[at(i)], unsigned(i));
    bool ok = true;
    for (std::size_t i = 0; i < items; ++i) ok &= a[i].h == b[i].h;
    CHECK(ok);
}
struct Near { std::uint64_t h = 1; };
struct Wide { std::uint64_t h = 1; char rest[90] = {}; };

// Small batches on one thread, and in a task, take a shorter way with a list kept between calls (up to 256 requests). The result is what
// the two rounds give when written out by hand, for either way, any batch size, and calls inside each other's functions.
struct Hop { int from, by; };                              // the small one: 12 bytes with its item
struct Wider { std::uint64_t a, b, c; };                        // too big for the shorter way
static void by_hand(std::vector<std::uint64_t>& v, std::size_t n, std::size_t batch, std::size_t each) {
    if (!batch) batch = 1;
    for (std::size_t from = 0; from < n; from += batch) {
        const std::vector<std::uint64_t> before = v;
        for (std::size_t i = from; i < n && i < from + batch; ++i) for (std::size_t k = 0; k < each; ++k) {
            std::uint64_t& x = v[work(i + k * 977, 2) % v.size()];
            x = x * 31 + before[(i + k) % v.size()];            // the order of the changes to one item shows
        }
    }
}
template <class C> static bool like_by_hand(std::size_t size, std::size_t n, std::size_t batch, std::size_t each) {
    topstack::GrowBuf<std::uint64_t> b;
    std::vector<std::uint64_t> want;
    for (std::size_t i = 0; i < size; ++i) { if (!b.push(i + 1)) return false; want.push_back(i + 1); }
    topstack::update_all(b, n, [&](std::size_t i, topstack::Changes<C>& change) {
        for (std::size_t k = 0; k < each; ++k) {
            C c{}; if constexpr (std::is_same_v<C, Wider>) c.a = b[(i + k) % size]; else c = b[(i + k) % size];
            change(work(i + k * 977, 2) % size, c);
        }
    }, [](std::uint64_t& x, const C& c) { if constexpr (std::is_same_v<C, Wider>) x = x * 31 + c.a; else x = x * 31 + c; }, batch);
    by_hand(want, n, batch, each);
    bool ok = true;
    for (std::size_t i = 0; i < size; ++i) ok &= b[i] == want[i];
    return ok;
}
static bool small_batches(std::size_t some) {
    bool ok = true;
    for (std::size_t size : {1, 2, 40}) for (std::size_t n : {1, 3, 255, 256, 257}) for (std::size_t batch : {0, 1, 7, 256, 257, 65536})
        if (!some || (size + n + batch) % 5 == some % 5) for (std::size_t each : {1, 3}) ok &= like_by_hand<std::uint64_t>(size, n, batch, each) && like_by_hand<Wider>(size, n, batch, each);
    ok &= like_by_hand<std::uint64_t>(9, 200, 200, 40);          // 8,000 changes: a list that isn't kept
    return ok && like_by_hand<std::uint64_t>(9, 5, 5, 1);
}
// A call of the same kind inside the first and the second function of another: neither sees the other's list.
static bool small_inside_small() {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < 8; ++i) if (!b.push(0)) return false;
    const auto inner = [](int k) {
        topstack::GrowBuf<int> c;
        for (int i = 0; i < 4; ++i) if (!c.push(0)) return -1;
        topstack::update_all(c, std::size_t(k + 5), [](std::size_t i, topstack::Changes<Hop>& change) { change(i % 4, Hop{0, 1}); }, [](int& x, const Hop& m) { x += m.by; }, 2);
        return c[0] + c[1] + c[2] + c[3];
    };
    for (int r = 0; r < 3; ++r)
        topstack::update_all(b, 24, [&](std::size_t i, topstack::Changes<Hop>& change) { change(i % 8, Hop{1, 1}); change((i + 1) % 8, Hop{1, inner(int(i % 3)) - int(i % 3) - 4}); },
                             [&](int& x, const Hop& m) { x += m.by + inner(1) - 6; }, 5);
    bool ok = true;
    for (int i = 0; i < 8; ++i) ok &= b[i] == 18;
    return ok;
}
struct Late { bool* to = nullptr; ~Late() { if (to) *to = like_by_hand<std::uint64_t>(5, 20, 4, 1); } };
static thread_local Late late;
static void small_everywhere() {
    CHECK(small_batches(0)); CHECK(small_inside_small());
    topstack::GrowBuf<char> good;                                // in tasks, many at once
    for (int i = 0; i < 40; ++i) if (!good.push(0)) return;
    topstack::parallel_for(good, [](std::size_t i, char& g) { g = small_batches(i % 5 + 1) && small_inside_small(); });
    bool ok = true;
    for (int i = 0; i < 40; ++i) ok &= good[i] == 1;
    CHECK(ok);
    // A thread's kept list goes when it ends; a call made after that, from another thread-local's destructor, does without.
    bool after = false;
    std::thread([&] { late.to = &after; like_by_hand<std::uint64_t>(5, 20, 4, 1); }).join();
    CHECK(after);
}

int main() {
    std::vector<double> same;
    for (unsigned t : {1u, 2u, 3u, 8u, 2u, 16u, 1u, 5u}) {
        topstack::set_parallel_threads(t);
        CHECK(topstack::parallel_threads() == t);
        one_after_another();
        for (std::size_t n : {0, 1, 2, 7, 64, 100, 1000, 20001}) { loop<char>(n, 1); loop<int>(n, 3); loop<double>(n < 1001 ? n : 1000, 40); loop<std::uint64_t>(n, 5); }
        loop<int>(20, 20000);
        trees();
        for (int hot : {0, 1}) { accounts(1000, 50000, 4096, hot); accounts(7, 3000, 100, hot); accounts(100000, 60000, 65536, hot); accounts(1, 100, 1, hot); }
        for (std::size_t batch : {5000, 100000}) { neighbours<Near>(5000, 40000, batch, 150); neighbours<Wide>(5000, 40000, batch, 150); neighbours<Near>(40, 20000, batch, 150); }
        sums(same);
        inside_each_other();
    }
    for (double x : same) CHECK(x == same[0]);
    for (unsigned t : {1u, 4u}) { topstack::set_parallel_threads(t); small_everywhere(); }
    topstack::set_parallel_threads(4);
    // Many short rounds, with the number of threads changing in between.
    topstack::GrowBuf<int> n;
    for (int i = 0; i < 4000; ++i) { if (!n.push(0)) return 1; }
    for (int r = 0; r < 600; ++r) { topstack::set_parallel_threads(unsigned(r % 7 + 1)); topstack::parallel_for(n, [&](std::size_t i, int& s) { s += int(work(i, 8) & 1) | 1; }); }
    bool ok = true;
    for (int i = 0; i < 4000; ++i) ok &= n[i] == 600;
    CHECK(ok);
    // Two threads of the program at once: one gets the workers, the other runs its loop itself.
    topstack::set_parallel_threads(4);
    std::vector<std::thread> two;
    for (int k = 0; k < 3; ++k) two.emplace_back([] { for (int r = 0; r < 20; ++r) { loop<int>(5000, 20); accounts(500, 5000, 1000, 1); } });
    for (auto& t : two) t.join();
    std::printf(failures ? "parallel_test FAILED\n" : "parallel_test passed\n");
    return failures != 0;
}
