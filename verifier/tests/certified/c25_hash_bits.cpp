#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V13: 64-bit bit mixing (splitmix64), a bitset in a buffer of words, and popcount by hand.
static std::uint64_t splitmix(std::uint64_t x) {
    std::uint64_t z = x + 0x9e3779b97f4a7c15ull;
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ull;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebull;
    return z ^ (z >> 31);
}

static int popcount(std::uint64_t w) {
    int n = 0;
    std::uint64_t v = w;
    for (int i = 0; i < 64; i++) {
        if ((v & 1ull) != 0) {
            n = n + 1;
        }
        v = v >> 1;
    }
    return n;
}

void bitset(int count, unsigned seed) {
    topstack::GrowBuf<std::uint64_t> words;
    for (int i = 0; i < 4; i++) {
        if (!words.push(0ull)) return;
    }
    std::uint64_t s = seed;
    for (int i = 0; i < count; i++) {
        s = splitmix(s);
        int bit = static_cast<int>(s & 255ull);
        int w = bit >> 6;
        if (w >= 0 && w < words.size()) {
            words[w] |= 1ull << (bit & 63);
        }
    }
    int total = 0;
    for (int w = 0; w < 4; w++) {
        if (w < words.size()) {
            int c = popcount(words[w]);
            total = total + c;
        }
    }
    unsigned flags = ~0u;
    flags &= ~(1u << 3);
    int sign = -(total % 7);
    std::cout << total << " " << flags << " " << sign << "\n";
}
