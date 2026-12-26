// update_all when most changes go to items next to each other, with changes that take from a few to 500 ns.   ./neighbours [threads]
#include <topstack/parallel.hpp>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <vector>
using u64 = std::uint64_t; using C = std::chrono::steady_clock;
static inline u64 mix(u64 x) { x += 0x9e3779b97f4a7c15; x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9; x = (x ^ (x >> 27)) * 0x94d049bb133111eb; return x ^ (x >> 31); }
constexpr u64 K = 1 << 20;
struct Item { long long n = 0; u64 h = 1; };
int main(int c, char** v) {
    const unsigned T = c > 1 ? unsigned(std::atoi(v[1])) : 2; topstack::set_parallel_threads(T);
    topstack::GrowBuf<Item> a; for (u64 i = 0; i < K; ++i) if (!a.push(Item{})) return 1;
    struct W { const char* name; int hot; u64 width; int work; std::size_t n, batch; };
    const W ws[] = {{"spread evenly, small change", 0, 1, 0, 16000000, 65536}, {"90% to 1000 neighbours, small change", 90, 1000, 0, 16000000, 65536}, {"99% to 1000 neighbours, small change", 99, 1000, 0, 16000000, 65536},
        {"50% to 1000 neighbours, small change", 50, 1000, 0, 16000000, 65536}, {"spread evenly, change with work", 0, 1, 60, 2000000, 65536}, {"90% to 1000 neighbours, with work", 90, 1000, 60, 2000000, 65536},
        {"90% to 1000 neighbours, a lot of work", 90, 1000, 400, 500000, 65536}, {"90% to 1000 neighbours, some work", 90, 1000, 15, 8000000, 65536}, {"90% to 1000 neighbours, 100 rounds", 90, 1000, 100, 2000000, 65536}, {"90% to 1000 neighbours, 200 rounds", 90, 1000, 200, 1000000, 65536}, {"90% to ONE item, with work", 90, 1, 60, 2000000, 65536}, {"90% to 1000 neighbours, batch 1024", 90, 1000, 0, 8000000, 1024}, {"spread evenly, batch 1024", 0, 1, 0, 8000000, 1024}};
    for (const W& w : ws) {
        double r[5];
        for (double& ms : r) {
            for (u64 i = 0; i < K; ++i) a[i] = Item{};
            const auto t0 = C::now();
            topstack::update_all(a, w.n, [&](std::size_t i, topstack::Changes<unsigned>& change) { const u64 k = mix(i); change(k % 100 < u64(w.hot) ? 300000 + (k >> 32) % w.width : (k >> 40) & (K - 1), unsigned(i)); },
                [&](Item& x, unsigned u) { ++x.n; x.h = x.h * 31 + u; for (int j = 0; j < w.work; ++j) x.h ^= x.h << 13, x.h ^= x.h >> 7; }, w.batch * T);
            ms = std::chrono::duration<double, std::milli>(C::now() - t0).count();
            long long n = 0; for (u64 i = 0; i < K; ++i) n += a[i].n; if (n != (long long)w.n) std::puts("WRONG");
        }
        std::sort(r, r + 5); std::printf("%-40s %7.0f ms\n", w.name, r[2]); std::fflush(stdout);
    }
}
