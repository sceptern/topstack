#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V13: floats, doubles, bitwise operations and unary minus.
struct Sample {
    double value = 0.0;
    float weight = 1.0f;
};

static double mean(topstack::GrowBuf<Sample>& xs) {
    double sum = 0.0;
    double wsum = 0.0;
    for (int i = 0; i < 1000; i++) {
        if (i < xs.size()) {
            sum += xs[i].value * xs[i].weight;
            wsum += xs[i].weight;
        }
    }
    double m = 0.0;
    if (wsum > 0.0) {
        m = sum / wsum;
    }
    return m;
}

void histogram(int n, unsigned seed) {
    topstack::GrowBuf<Sample> xs;
    unsigned s = seed;
    for (int i = 0; i < n; i++) {
        s ^= s << 13;
        s ^= s >> 17;
        s ^= s << 5;
        double v = static_cast<double>(s & 1023u) / 1024.0;
        if (!xs.push(Sample{v, 0.5f + static_cast<float>(i % 3)})) return;
    }
    double m = mean(xs);
    topstack::GrowBuf<int> bins;
    for (int b = 0; b < 8; b++) {
        if (!bins.push(0)) return;
    }
    for (int i = 0; i < n; i++) {
        if (i < xs.size()) {
            double scaled = xs[i].value * 8.0;
            if (scaled >= 0 && scaled < 8) {
                int b = static_cast<int>(scaled);
                if (b >= 0 && b < bins.size()) {
                    bins[b] = bins[b] + 1;
                }
            }
        }
    }
    int below = -bins[0 % 8];
    std::uint64_t mask = ~0ull >> 60;
    std::cout << m << " " << below << " " << mask << "\n";
}
