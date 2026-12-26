// Optimistic updates, two rounds, and the two combined, on a store of small items.   ./bench_combined [threads]
//   optimistic   change the item at once; if another thread was first, start again
//   two rounds   round 1 reads and notes the changes for each item's owner; round 2: each owner applies its own
//   combined     change the item at once, like optimistic. An item two threads fought over is "busy" from then on:
//                changes to it are noted for its owner, as in two rounds, and applied at the end of the batch
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <mutex>
#include <thread>
#include <vector>
using namespace std; using C = chrono::steady_clock; using u64 = uint64_t; using u32 = uint32_t;
int T = 2;
static inline u64 mix(u64 x) { x += 0x9e3779b97f4a7c15; x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9; x = (x ^ (x >> 27)) * 0x94d049bb133111eb; return x ^ (x >> 31); }
template <class F> void par(F f) { vector<thread> w; for (int t = 1; t < T; t++) w.emplace_back(f, t); f(0); for (auto& x : w) x.join(); }
struct alignas(64) Lk { mutex m; };
struct alignas(64) Item { atomic<u64> ver{0}; atomic<u64> w[4]{}; };          // four words that must change together
constexpr auto RX = memory_order_relaxed;
struct Barrier { atomic<int> n{0}, turn{0}; void wait(int& my) { my ^= 1; if (n.fetch_add(1) == T - 1) { n = 0; turn.store(my, memory_order_release); }
    else { int s = 0; while (turn.load(memory_order_acquire) != my) if (++s > 2000) this_thread::yield(); } } };
constexpr long N = 16000000; constexpr u64 K = 1 << 20;
atomic<long> torn{0}, retries{0}, noted{0}; atomic<u64> sink{0};
static inline void bump(Item& x) { for (auto& y : x.w) y.store(y.load(RX) + 1, RX); }   // only while nobody else touches x
static inline bool read(Item& x, u64& s) { u64 q = x.ver.load(memory_order_acquire); if (q & 1) return false; u64 a = x.w[0].load(RX), b = x.w[3].load(RX);
    atomic_thread_fence(memory_order_acquire); if (x.ver.load(RX) != q) return false; if (a != b) torn++; s += a; return true; }
static inline bool write(Item& x) { u64 q = x.ver.load(RX); if ((q & 1) || !x.ver.compare_exchange_strong(q, q + 1, memory_order_acquire)) return false;
    atomic_thread_fence(memory_order_release); bump(x); x.ver.store(q + 2, memory_order_release); return true; }
int main(int c, char** v) {
    if (c > 1) T = atoi(v[1]);
    auto L = make_unique<Lk[]>(4096); vector<Item> a(K); vector<vector<u32>> box(T * T); for (auto& b : box) b.resize(1 << 16);
    printf("%d threads, %ldM requests, %llu items, milliseconds (middle of 5)\n", T, N / 1000000, (unsigned long long)K);
    for (int hot : {0, 50, 90}) for (int wr : {10, 50}) {                        // hot: percent of requests that go to 16 popular items
        auto item = [&](u64 k) -> u32 { return int((k >> 20) % 100) < hot ? u32((k & 15) * 65521 % K) : u32((k >> 32) & (K - 1)); };
        auto isw = [&](u64 k) { return int((k >> 8) % 100) < wr; };
        u64 want = 0; for (long i = 0; i < N; i++) want += isw(mix(i));
        auto run = [&](const char* name, auto body) { vector<double> r; for (int i = 0; i < 5; i++) { for (auto& x : a) { x.ver.store(0, RX); for (auto& y : x.w) y.store(0, RX); } retries = noted = 0;
                auto t0 = C::now(); par(body); r.push_back(chrono::duration<double, milli>(C::now() - t0).count()); }
            u64 got = 0; for (auto& x : a) { got += x.w[0].load(); if (x.w[0].load() != x.w[3].load()) torn++; } if (got != want) printf("WRONG TOTAL in %s\n", name); sort(r.begin(), r.end()); return r[2]; };
        int keep = T; T = 1; double one = run("one", [&](int) { u64 s = 0; for (long i = 0; i < N; i++) { u64 k = mix(i); auto& x = a[item(k)]; if (isw(k)) bump(x); else s += x.w[0].load(RX) + x.w[3].load(RX); } sink += s; }); T = keep;
        double lk = run("locks", [&](int t) { u64 s = 0; for (long i = N * t / T; i < N * (t + 1) / T; i++) { u64 k = mix(i); u32 j = item(k); lock_guard g(L[j & 4095].m); if (isw(k)) bump(a[j]); else s += a[j].w[0].load(RX); } sink += s; });
        double op = run("optimistic", [&](int t) { u64 s = 0; long rt = 0; for (long i = N * t / T; i < N * (t + 1) / T; i++) { u64 k = mix(i); auto& x = a[item(k)];
                if (isw(k)) while (!write(x)) { rt++; __builtin_ia32_pause(); } else while (!read(x, s)) { rt++; __builtin_ia32_pause(); } } sink += s; retries += rt; });
        long oprt = retries;
        auto rounds = [&](long each, bool both) { Barrier B; vector<long> cnt(T * T * 8);
            return run(both ? "combined" : "two rounds", [&](int t) { int my = 0; u64 s = 0; long rt = 0, nt = 0; u32 busy[256]; fill(busy, busy + 256, ~0u);
                const long lo = N * t / T, hi = N * (t + 1) / T, R = (N / T + each) / each + 1; vector<long> c(T);
                for (long r = 0; r < R; r++) { fill(c.begin(), c.end(), 0);
                    for (long i = lo + r * each; i < min(hi, lo + (r + 1) * each); i++) { u64 k = mix(i); u32 j = item(k); auto& x = a[j]; auto note = [&] { int p = int(u64(j) * T / K); box[t * T + p][c[p]++] = j; nt++; };
                        if (!isw(k)) { if (!both) { s += x.w[0].load(RX); if (x.w[0].load(RX) != x.w[3].load(RX)) torn++; } else while (!read(x, s)) { rt++; __builtin_ia32_pause(); } }
                        else if (!both || busy[(j * 2654435761u) >> 24] == j) note();
                        else if (!write(x)) { rt++; busy[(j * 2654435761u) >> 24] = j; note(); } }
                    for (int p = 0; p < T; p++) cnt[(t * T + p) * 8] = c[p];
                    B.wait(my); for (int q = 0; q < T; q++) { u32* z = box[q * T + t].data(); long m = cnt[(q * T + t) * 8]; for (long i = 0; i < m; i++) bump(a[z[i]]); } B.wait(my); }
                sink += s; retries += rt; noted += nt; }); };
        double t64 = rounds(1 << 16, false), t1 = rounds(1024, false), c64 = rounds(1 << 16, true); long cr = retries, cn = noted; double c1 = rounds(1024, true), ts = rounds(32, false), cs = rounds(32, true);
        if (c > 2) { auto row = [&](const char* n, double ms) { printf("ROW C++|%s|%d|%d|%.1f\n", n, hot, wr, ms); }; row("one thread", one); row("locks", lk); row("optimistic", op); row("two rounds", t64); row("two rounds, batches of 1024", t1); fflush(stdout); continue; }
        printf("%2d%% to 16 popular items, %2d%% writes | one thread %4.0f | locks %4.0f | optimistic %4.0f (%ld retries) | two rounds, batch 65536/1024/32: %4.0f %4.0f %4.0f | combined %4.0f %4.0f %4.0f (%ld retries, %ld noted of %llu)\n",
               hot, wr, one, lk, op, oprt, t64, t1, ts, c64, c1, cs, cr, cn, (unsigned long long)want); fflush(stdout); }
    printf("half-done changes seen: %ld\n", torn.load());
}
