// The store benchmark with TopStack's own update_all.   ./store [threads] rows
#include <topstack/parallel.hpp>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <vector>
using u64 = std::uint64_t; using u32 = std::uint32_t; using C = std::chrono::steady_clock;
static inline u64 mix(u64 x) { x += 0x9e3779b97f4a7c15; x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9; x = (x ^ (x >> 27)) * 0x94d049bb133111eb; return x ^ (x >> 31); }
constexpr std::size_t N = 16000000; constexpr u64 K = 1 << 20;
struct Item { u64 w[4] = {}; };
struct alignas(64) Slot { Item v; };
thread_local u64 reads = 0;     // external, so the reads can't be dropped
int main(int c, char** v) {
    const unsigned T = c > 1 ? unsigned(std::atoi(v[1])) : 2; topstack::set_parallel_threads(T);
    for (u64 hot : {0, 50, 90}) for (u64 wr : {10, 50}) {
        auto item = [=](u64 k) { return u32((k >> 20) % 100 < hot ? (k & 15) * 65521 % K : (k >> 32) & (K - 1)); };
        auto isw = [=](u64 k) { return (k >> 8) % 100 < wr; };
        const long long want = topstack::parallel_sum(N, [&](std::size_t i) { return (long long)isw(mix(i)); });
        auto med = [&](const char* name, auto once) { double r[5]; for (double& x : r) x = once(); std::sort(r, r + 5); std::printf("ROW TopStack|%s|%d|%d|%.1f\n", name, int(hot), int(wr), r[2]); std::fflush(stdout); };
        static topstack::GrowBuf<Slot> a;
        for (std::size_t batch : {std::size_t(65536), std::size_t(1024)}) med(batch == 1024 ? "update_all, batches of 1024 a thread" : "update_all", [&] {
            a.clear(); for (u64 i = 0; i < K; ++i) if (!a.push(Slot{})) std::abort();
                        const auto t0 = C::now();
            topstack::update_all(a, N, [&](std::size_t i, topstack::Changes<char>& change) { const u64 k = mix(i); const u32 j = item(k); if (isw(k)) change(j, 0); else reads += a[j].v.w[0] + a[j].v.w[3]; },
                                 [](Slot& s, char) { for (u64& y : s.v.w) ++y; }, batch * T);
            const double ms = std::chrono::duration<double, std::milli>(C::now() - t0).count();
            if (topstack::parallel_sum(K, [&](std::size_t i) { return (long long)a[i].v.w[0]; }) != want) std::puts("WRONG TOTAL");
            return ms; });

    }
}
