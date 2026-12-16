#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>

// Ordinary C++ next to TopStack code. The ordinary statements inside a certified
// function are islands: they may compute ints for the TopStack code and read its ints,
// but not touch its memory. Ordinary functions and classes sit in the same file.
struct Stats {
    std::vector<int> samples;
    std::string label = "stats";
    int largest() const { return samples.empty() ? 0 : *std::max_element(samples.begin(), samples.end()); }
};

static int clamp_to(int x, int hi) {
    int r = x;
    if (r > hi) {
        r = hi;
    }
    if (r < 0) {
        r = 0;
    }
    return r;
}

void histogram(int n) {
    std::vector<int> input;
    for (int i = 0; i < n; ++i) input.push_back((i * 7) % 10);
    int count = static_cast<int>(input.size());
    topstack::GrowBuf<int> bins;
    for (int b = 0; b < 10; b++) {
        if (!bins.push(0)) return;
    }
    for (int i = 0; i < count; i++) {
        int v = input[i];
        int slot = clamp_to(v, 9);
        if (slot >= 0 && slot < bins.size()) {
            bins[slot] = bins[slot] + 1;
        }
    }
    int peak = 0;
    for (int b = 0; b < 10; b++) {
        if (b < bins.size()) {
            int here = bins[b];
            std::cout << "bin " << b << ": " << here << "\n";
            if (here > peak) {
                peak = here;
            }
        }
    }
    Stats s;
    s.samples = input;
    int largest = s.largest();
    std::cout << s.label << " peak " << peak << " largest " << largest << "\n";
}

int main() {
    histogram(25);
    return 0;
}
