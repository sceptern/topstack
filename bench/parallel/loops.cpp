// parallel_for in short loops: straight on, or with a pause between loops in which the caller works alone. Prints the middle time of a loop, in microseconds.
#include <topstack/stack.hpp>
#include <topstack/parallel.hpp>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
using U = std::uint64_t; using C = std::chrono::steady_clock;
static const std::size_t kSizes[] = {1000, 16384, 65536, 262144};
static double us(C::time_point a) { return std::chrono::duration<double, std::micro>(C::now() - a).count(); }
int main(int c, char** v) {
    topstack::set_parallel_threads(c > 1 ? std::atoi(v[1]) : 8); topstack::Scope s;
    std::vector<double> all[2][4][3];
    for (int pass = 0; pass < 5; pass++) for (int gap : {0, 1000}) for (int size = 0; size < 4; size++) for (int w = 0; w < 3; w++) {
        const std::size_t n = kSizes[size]; topstack::GrowBuf<U> b; U* f = b.extend(n); for (std::size_t i = 0; i < n; i++) f[i] = i;
        std::vector<double>& ts = all[gap != 0][size][w];
        for (int r = 0; r < 60; r++) {
            auto g = C::now(); while (us(g) < gap) {}
            std::size_t beg = std::size_t(r) * 7919 % (n - n / 17 + 1); auto a = C::now();
            if (w == 0) topstack::parallel_for(b, ([&](std::size_t, U& x) noexcept { x += r; }));
            else if (w == 1) topstack::parallel_for(b, ([&](std::size_t, U& x) noexcept { for (int j = 0; j < 16; j++) x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL; }));
            else topstack::parallel_for(b, ([&](std::size_t i, U& x) noexcept { x += r; if (i - beg < n / 17) for (int j = 0; j < 256; j++) x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL; }));
            ts.push_back(us(a));
        }
    }
    for (int g = 0; g < 2; g++) {
        double logs = 0;
        for (int size = 0; size < 4; size++) for (int w = 0; w < 3; w++) {
            auto& ts = all[g][size][w]; std::sort(ts.begin(), ts.end()); const double mid = ts[ts.size() / 2]; logs += std::log(mid);
            std::printf("%-14s %7zu items, %-7s %8.1f us\n", g ? "after a pause" : "straight on", kSizes[size], w == 0 ? "add" : w == 1 ? "mix" : "moving", mid);
        }
        std::printf("%-14s average (geometric)   %8.1f us\n", g ? "after a pause" : "straight on", std::exp(logs / 12));
    }
}
