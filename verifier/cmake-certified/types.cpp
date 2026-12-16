#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V11: a 32-bit FNV-1a hash table of counts with 64-bit totals and size_t sizes, and a
// 64-bit linear congruential generator driving a random walk. Unsigned arithmetic wraps by
// definition; every narrowing is a cast.
struct Slot {
    std::uint32_t key = 0;
    std::uint64_t count = 0;
    bool used = false;
};

static std::uint32_t fnv(std::uint32_t h, int v) {
    std::uint32_t x = (h + static_cast<std::uint32_t>(v)) * 16777619u;
    return x;
}

static std::uint64_t lcg(std::uint64_t s) {
    return s * 6364136223846793005ull + 1442695040888963407ull;
}

void hash_counts(int n, int buckets) {
    if (buckets <= 0) return;
    topstack::GrowBuf<Slot> table;
    for (int i = 0; i < buckets; i++) {
        if (!table.push(Slot{0u, 0ull, false})) return;
    }
    std::uint32_t h = 2166136261u;
    std::uint32_t nb = static_cast<std::uint32_t>(buckets);
    long long total = 0;
    for (int i = 0; i < n; i++) {
        h = fnv(h, i % 17);
        std::uint32_t r = 0;
        if (nb <= 0) return;
        r = h % nb;
        int b = static_cast<int>(r);
        if (b >= 0 && b < table.size()) {
            table[b].key = h;
            table[b].count = table[b].count + 1;
            table[b].used = true;
        }
        total = total + static_cast<long long>(i);
    }
    std::size_t used = 0;
    for (int i = 0; i < buckets; i++) {
        if (i < table.size() && table[i].used) {
            used = used + 1;
        }
    }
    std::size_t size = table.size();
    std::printf("hash_counts: %zu of %zu buckets used, total %lld\n", used, size, total);
}

void random_walk(int steps) {
    topstack::Scope s;
    std::uint64_t* state = topstack::make<std::uint64_t>(42ull);
    if (!state) return;
    topstack::GrowBuf<long long> path;
    long long pos = 0;
    for (int i = 0; i < steps; i++) {
        *state = lcg(*state);
        bool up = *state / 4294967296ull % 2ull == 0;   // a high bit: the low bit of an LCG alternates
        if (up) {
            pos = pos + 1;
        } else {
            pos = pos - 1;
        }
        if (!path.push(pos)) return;
    }
    long long last = 0;
    std::size_t k = 0;
    while (k < path.size()) {
        last = path[k];
        k = k + 1;
    }
    std::printf("random_walk: %d steps, ends at %lld\n", steps, last);
}
