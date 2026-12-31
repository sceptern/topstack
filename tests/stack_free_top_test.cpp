// Stack::free_top: random pushes of 1..70000 bytes at alignments 1..64 and pops of them.
// After each pop the top must be where the popped bytes began, and exactly the relay
// counts of 64 KB regions whose start lay in the popped bytes must be reset, as rewind
// resets them. Also: free_top refuses bytes that aren't the top.
#include <topstack/stack.hpp>
#include <cstdio>
#include <vector>
using namespace topstack;
static std::uint64_t rng = 88172645463325252ull;
static std::uint64_t next() { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return rng; }
int main() {
    auto [st, err] = Stack::create(std::size_t(1) << 30);
    if (!st) return 2;
    const std::uintptr_t block = os::block_of(st->base());
    constexpr unsigned rb = relay::region_bits;
    std::vector<std::pair<char*, std::size_t>> live;
    std::size_t checks = 0, crossings = 0;
    for (int i = 0; i < 2'000'000; ++i) {
        bool push = live.empty() || (next() % 2 == 0 && st->used() < (std::size_t(200) << 20));
        if (push) {
            std::size_t n = next() % 8 == 0 ? 1 + next() % 70000 : 1 + next() % 64;
            std::size_t al = std::size_t(1) << (next() % 7);
            char* p = static_cast<char*>(st->alloc(n, al));
            if (!p) return 3;
            live.push_back({p, n});
        } else {
            auto [p, n] = live.back();
            live.pop_back();
            const auto a = reinterpret_cast<std::uintptr_t>(p);
            const auto e = a + n;
            const std::size_t lo = (a - block) >> rb, hi = (e - 1 - block) >> rb;
            relay::Rec* c = relay::recs(block);
            for (std::size_t r = (lo ? lo - 1 : 0); r <= hi + 1; ++r) c[r].count = 7;
            if (!st->free_top(p, n)) { std::puts("free_top refused"); return 4; }
            if (reinterpret_cast<std::uintptr_t>(st->base()) + st->used() != a) { std::puts("top wrong"); return 5; }
            for (std::size_t r = (lo ? lo - 1 : 0); r <= hi + 1; ++r) {
                const std::uintptr_t start = block + (r << rb);
                const bool freed = start >= a && start < e;
                if ((c[r].count == 0) != freed) { std::printf("region %zu: count %u, freed %d (a=%zx n=%zu)\n", r, c[r].count, freed, a - block, n); return 6; }
                crossings += freed;
                ++checks;
            }
            // the bytes alignment padding left between live allocations stay; free_top only
            // frees exactly [p, p+n) when p+n is the top, as the old code required
            const auto top = reinterpret_cast<std::uintptr_t>(st->base()) + st->used();
            if (!live.empty()) {
                auto [q, m] = live.back();
                if (reinterpret_cast<std::uintptr_t>(q) + m != top) {   // padding above it: free that too
                    if (!st->free_top(q + m, top - (reinterpret_cast<std::uintptr_t>(q) + m))) { std::puts("pad refused"); return 7; }
                }
            }
        }
    }
    // refusals: not the top, and below the base
    char* p = static_cast<char*>(st->alloc(16, 8));
    char* q = static_cast<char*>(st->alloc(16, 8));
    if (st->free_top(p, 16)) { std::puts("freed a non-top"); return 8; }
    if (st->free_top(q, 8)) { std::puts("freed a wrong size"); return 9; }
    if (!st->free_top(q, 16) || !st->free_top(p, 16)) { std::puts("top refused"); return 10; }
    std::printf("%zu region checks, %zu region starts freed\nall checks passed\n", checks, crossings);
}
