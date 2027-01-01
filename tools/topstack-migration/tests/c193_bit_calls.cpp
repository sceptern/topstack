// V105: std::rotl and its like for every shift, and counted bits.
#include <bit>
#include <cstdint>
#include <cstdio>
#include <vector>

static uint32_t mix(const std::vector<uint32_t>& v) {
    uint32_t h = 7;
    for (std::size_t i = 0; i < v.size(); i++) h = std::rotl(h ^ v[i], static_cast<int>(i * 9)) + std::rotr(v[i], 3);
    return h;
}

int main() {
    std::vector<uint32_t> v = {1u, 0x80000001u, 77u, 0u, 0xFFFFFFFFu, 12345u};
    std::printf("%u\n", mix(v));
    unsigned turn[2] = {5u, 31u};
    std::printf("%u\n", std::rotl(v[5], turn[1]));
    uint64_t w = 0x8000000000000001ull;
    for (int s = -65; s <= 65; s += 13) std::printf("%llx %llx\n", (unsigned long long)std::rotl(w, s), (unsigned long long)std::rotr(w, s));
    for (uint32_t x : v) {
        int n = std::popcount(x);
        bool one = std::has_single_bit(x);
        int b = __builtin_popcount(x);
        std::printf("%d %d %d\n", n, one ? 1 : 0, b);
    }
}
