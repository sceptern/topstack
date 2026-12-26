// A small server: client threads ask for changes to a map of a million items. With Queue one owner thread has the map and the clients
// send it requests; the others are one mutex around the map, and one thread that does everything.   ./queue [clients]
#include <topstack/hash_map.hpp>
#include <topstack/queue.hpp>
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <thread>
#include <vector>
using u64 = std::uint64_t; using C = std::chrono::steady_clock;
static u64 mix(u64 x) { x += 0x9e3779b97f4a7c15; x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9; x = (x ^ (x >> 27)) * 0x94d049bb133111eb; return x ^ (x >> 31); }
struct Item { long long a = 0, b = 0; };
struct Req { int key; int add; };
struct Batch { int n; Req r[63]; };
constexpr int K = 1 << 20;
static int T; static long long N;
static bool hot;
static int key(u64 k) { return hot ? int(k & 15) * 65521 % K : int(k >> 40) & (K - 1); }
template <class F> static double run(int threads, const F& f) { auto t0 = C::now(); std::vector<std::thread> w; for (int t = 0; t < threads; ++t) w.emplace_back([&, t] { f(t); }); for (auto& x : w) x.join(); return std::chrono::duration<double, std::milli>(C::now() - t0).count(); }
template <class F> static double med(const F& f) { std::vector<double> r; for (int i = 0; i < 5; ++i) r.push_back(f()); std::sort(r.begin(), r.end()); return r[2]; }
static void fill(topstack::HashMap<int, Item>& m) { for (int i = 0; i < K; ++i) m.put(i, Item{}); }
static void apply(topstack::HashMap<int, Item>& m, const Req& q) { auto i = m.find(q.key); if (i >= 0) { m.value(i).a += q.add; ++m.value(i).b; } }
static void check(long long got) { if (got != N) std::printf("WRONG %lld %lld\n", got, N); }
static long long total(topstack::HashMap<int, Item>& m) { long long s = 0; for (int i = 0; i < K; ++i) s += m.value(m.find(i)).b; return s; }

int main(int c, char** v) {
    T = c > 1 ? std::atoi(v[1]) : 1;
    for (int h = 0; h < 2; ++h) { hot = h; N = 4000000 / T * T; const long long each = N / T;
        std::printf("%d client(s), 4M changes, %s\n", T, hot ? "all to 16 popular items" : "spread over 1M items");
        std::printf("  Queue, one request at a time           %6.0f ms\n", med([&] { topstack::HashMap<int, Item> m; fill(m); topstack::Queue<Req> q(4096); std::atomic<int> left{T};
            auto t0 = C::now(); std::thread cl([&] { run(T, [&](int t) { for (long long i = each * t; i < each * (t + 1); ++i) q.push(Req{key(mix(i)), 3}); }); q.close(); });
            Req r; while (q.pop(r)) apply(m, r); cl.join(); double ms = std::chrono::duration<double, std::milli>(C::now() - t0).count(); check(total(m)); return ms; }));
        std::printf("  Queue, 63 requests at a time           %6.0f ms\n", med([&] { topstack::HashMap<int, Item> m; fill(m); topstack::Queue<Batch> q(256);
            auto t0 = C::now(); std::thread cl([&] { run(T, [&](int t) { Batch b; b.n = 0; for (long long i = each * t; i < each * (t + 1); ++i) { b.r[b.n++] = Req{key(mix(i)), 3}; if (b.n == 63) { q.push(b); b.n = 0; } } if (b.n) q.push(b); }); q.close(); });
            Batch b; while (q.pop(b)) for (int i = 0; i < b.n; ++i) apply(m, b.r[i]); cl.join(); double ms = std::chrono::duration<double, std::milli>(C::now() - t0).count(); check(total(m)); return ms; }));
        std::printf("  one mutex and a HashMap                %6.0f ms\n", med([&] { topstack::HashMap<int, Item> m; fill(m); std::mutex mu;
            double ms = run(T, [&](int t) { for (long long i = each * t; i < each * (t + 1); ++i) { Req r{key(mix(i)), 3}; std::lock_guard g(mu); apply(m, r); } }); check(total(m)); return ms; }));
        std::printf("  one thread and a HashMap               %6.0f ms\n", med([&] { topstack::HashMap<int, Item> m; fill(m); auto t0 = C::now(); for (long long i = 0; i < N; ++i) apply(m, Req{key(mix(i)), 3}); double ms = std::chrono::duration<double, std::milli>(C::now() - t0).count(); check(total(m)); return ms; }));
        std::fflush(stdout);
    }
    // a client that must have the answer before it goes on
    const int A = 200000; hot = false;
    std::printf("asking for a value and waiting for the answer, one client\n");
    { topstack::HashMap<int, Item> m; fill(m); topstack::Queue<Req> q(64); topstack::Queue<Item> back(64); std::thread o([&] { Req r; while (q.pop(r)) back.push(m.value(m.find(r.key))); });
      long long s = 0; auto t0 = C::now(); for (int i = 0; i < A; ++i) { q.push(Req{key(mix(i)), 0}); Item x; back.pop(x); s += x.b; } double ns = std::chrono::duration<double, std::nano>(C::now() - t0).count() / A; q.close(); o.join(); std::printf("  Queue, both ways %5.0f ns each%s\n", ns, s ? "!" : ""); }
}
