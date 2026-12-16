#include <cstddef>
#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V11: unsigned, 64-bit and bool values. Every implicit conversion keeps the value
// (int to long long, unsigned to long long or uint64_t, a non-negative literal to an
// unsigned type); everything else is written as a cast. Unsigned arithmetic wraps.
struct Entry {
    std::uint32_t hash = 0;
    long long weight = 0;
    bool live = false;
};

// FNV-1a over one int, in 32-bit unsigned arithmetic.
static unsigned mix(unsigned h, int v) {
    unsigned x = h;
    x = (x + static_cast<unsigned>(v)) * 16777619u;
    return x;
}

static std::uint64_t widen(unsigned a, long long b) {
    std::uint64_t r = a;
    r = r * 3ull + static_cast<std::uint64_t>(b);
    return r;
}

void table(int n, unsigned seed, bool keep) {
    topstack::GrowBuf<Entry> entries;
    topstack::GrowBuf<std::size_t> sizes;
    long long total = 0;
    unsigned h = seed;
    for (int i = 0; i < n; i++) {
        h = mix(h, i);
        long long w = static_cast<long long>(h % 1000u) - 500;
        if (!entries.push(Entry{h, w, keep || w > 0})) return;
        total = total + w;
        if (!sizes.push(entries.size())) return;
    }
    std::size_t count = entries.size();
    std::size_t live = 0;
    for (int k = 0; k < n; k++) {
        if (k < entries.size() && entries[k].live) {
            live = live + 1;
        }
    }
    bool any = live > 0;
    if (any && count > 1) {
        entries[0].live = false;
        entries[0].weight = total / 2;
    }
    std::uint64_t acc = widen(h, total);
    std::cout << acc << " " << live << "\n";
}

void counters(unsigned limit) {
    topstack::Scope s;
    std::uint64_t* big = topstack::make<std::uint64_t>(18446744073709551615ull);
    if (!big) return;
    *big = *big + 1;
    unsigned* small = topstack::make<unsigned>(0u);
    if (!small) return;
    unsigned i = 0;
    while (i < limit && i < 100) {
        *small = *small - 1;
        i = i + 1;
    }
    int back = static_cast<int>(*small % 7u);
    long long down = 0 - static_cast<long long>(*big);
    if (back > 3 && down == 0) {
        std::cout << "wrapped\n";
    }
}
