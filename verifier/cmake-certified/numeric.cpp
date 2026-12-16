#include <cstdint>
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V13: floating point and bit operations. Built with -ffp-contract=off -frounding-math (a source property
// in CMakeLists.txt): every float operation rounds on its own.

struct Stats {
    double mean = 0.0;
    double m2 = 0.0;
    int n = 0;
};

// Welford's running mean and variance.
static void add_sample(Stats& s, double x) {
    s.n = s.n + 1;
    double d = x - s.mean;
    s.mean += d / s.n;
    s.m2 += d * (x - s.mean);
}

// A xorshift32 generator, scaled to [0, 1).
static unsigned xorshift(unsigned x) {
    unsigned y = x;
    y ^= y << 13;
    y ^= y >> 17;
    y ^= y << 5;
    return y;
}

void numeric_demo(int n) {
    topstack::GrowBuf<double> xs;
    unsigned seed = 2463534242u;
    for (int i = 0; i < n; i++) {
        seed = xorshift(seed);
        double u = static_cast<double>(seed >> 8) / 16777216.0;
        if (!xs.push(u * 10.0 - 5.0)) return;
    }
    Stats st;
    for (int i = 0; i < n; i++) {
        if (i < xs.size()) {
            add_sample(st, xs[i]);
        }
    }
    double var = 0.0;
    if (st.n > 1) {
        var = st.m2 / (st.n - 1);
    }
    // a histogram of 10 bins over [-5, 5): the conversion to int is guarded
    topstack::GrowBuf<int> bins;
    for (int b = 0; b < 10; b++) {
        if (!bins.push(0)) return;
    }
    for (int i = 0; i < n; i++) {
        if (i < xs.size()) {
            double pos = xs[i] + 5.0;
            if (pos >= 0 && pos < 10) {
                int b = static_cast<int>(pos);
                if (b >= 0 && b < bins.size()) {
                    bins[b] += 1;
                }
            }
        }
    }
    int fullest = 0;
    int most = -1;
    for (int b = 0; b < 10; b++) {
        if (b < bins.size() && bins[b] > most) {
            most = bins[b];
            fullest = b;
        }
    }
    std::uint32_t mask = ~0u >> (fullest & 31);
    double mean = st.mean;
    std::printf("numeric_demo: mean %.3f, variance %.3f, fullest bin %d (%d samples), mask %08x\n",
                mean, var, fullest, most, mask);
}
