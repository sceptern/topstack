// larson: Larson and Krishnan's server simulation (ISMM 1998), as Hoard and mimalloc-bench run it.
//
// Each thread owns a slice of 5,000 blocks of 8 to 1,000 bytes. It frees a random block and
// allocates a new one of a random size in its place, 500,000 times (100 rounds of 5,000).
// Then it starts a new thread, hands it the slice and exits, so most frees are of blocks
// another, often finished, thread allocated. The main thread made the first blocks.
// The score is replacements per second over a fixed time; higher is better.
//
//   ./larson [threads=4] [seconds=5] [respawn=1]
// respawn=0 keeps the same threads for the whole run (no hand-over): a steady-state view.
//
// Same parameters as mimalloc-bench's "larson 5 8 1000 5000 100 4141 N".
//
// SlotPool (ALLOC_SLOT): a SlotPool belongs to one thread at a time, so each slice comes
// with its own pools, and the next thread takes the pools over with the slice. The first
// blocks are shuffled within each slice only, so every block is freed into its own pool.
#include "common.hpp"
#include <unistd.h>

namespace {
constexpr std::uint32_t kMin = 8, kMax = 1000, kChunks = 5000, kRounds = 100;
struct Slot { void* p; std::uint32_t n; };
struct Data {
    Slot* blocks;
    cb::Rng rng{1};
    long long ops = 0;
    std::atomic<bool> finished{false};
#if defined(ALLOC_SLOT)
    cb::SlotPools* slots = nullptr;   // the slice's pools, handed on with it
#endif
};
std::atomic<bool> stop{false};
std::atomic<long long> total_ops{0};
std::atomic<long long> generations{0};
std::atomic<int> alive{0};
bool respawn = true;

inline void replace(Data& d) {
    const std::uint32_t v = d.rng.below(kChunks);
    cb::obj_free(d.blocks[v].p, d.blocks[v].n);
    const std::uint32_t n = kMin + d.rng.below(kMax - kMin);
    char* b = static_cast<char*>(cb::obj_alloc(n));
    b[0] = 'a';
    volatile char* vb = b;
    (void)vb[0];
    vb[1] = 'b';
    d.blocks[v] = {b, n};
}

void generation(Data* d) {
#if defined(ALLOC_SLOT)
    cb::t_slots = d->slots;
#endif
    long long ops = 0;
    do {
        for (std::uint32_t i = 0; i < kChunks * kRounds; ++i) {
            if (stop.load(std::memory_order_relaxed)) break;
            replace(*d);
            ++ops;
        }
    } while (!respawn && !stop.load(std::memory_order_relaxed));
    total_ops.fetch_add(ops, std::memory_order_relaxed);
    generations.fetch_add(1, std::memory_order_relaxed);
    if (!stop.load(std::memory_order_relaxed)) {
        alive.fetch_add(1);
        std::thread(generation, d).detach();      // the next thread takes over the slice
    } else {
        d->finished.store(true);
    }
    alive.fetch_sub(1);
}
} // namespace

int main(int argc, char** argv) {
    const int threads = cb::arg_int(argc, argv, 1, 4);
    const int seconds = cb::arg_int(argc, argv, 2, 5);
    respawn = cb::arg_int(argc, argv, 3, 1) != 0;

    // Warm-up on the main thread, as in the original: make every block, shuffle,
    // then 4 x chunks replacements per slice.
    std::vector<Slot> all(std::size_t(threads) * kChunks);
    std::vector<Data> data(threads);
    cb::Rng w(4141);
#if defined(ALLOC_SLOT)
    std::vector<cb::SlotPools> slot_pools(threads);
    for (int t = 0; t < threads; ++t) {
        data[t].slots = &slot_pools[t];
        cb::t_slots = data[t].slots;
        Slot* sl = all.data() + std::size_t(t) * kChunks;
        for (std::uint32_t i = 0; i < kChunks; ++i) { sl[i].n = kMin + w.below(kMax - kMin); sl[i].p = cb::obj_alloc(sl[i].n); static_cast<char*>(sl[i].p)[0] = 'a'; }
        for (std::uint32_t i = kChunks; i > 1; --i) std::swap(sl[i - 1], sl[w.below(i)]);
    }
#else
    for (auto& s : all) { s.n = kMin + w.below(kMax - kMin); s.p = cb::obj_alloc(s.n); static_cast<char*>(s.p)[0] = 'a'; }
    for (std::size_t i = all.size(); i > 1; --i) std::swap(all[i - 1], all[w.below(std::uint32_t(i))]);
#endif
    for (int t = 0; t < threads; ++t) {
        data[t].blocks = all.data() + std::size_t(t) * kChunks;
        data[t].rng = cb::Rng(4141 + 17 * t);
#if defined(ALLOC_SLOT)
        cb::t_slots = data[t].slots;
#endif
        for (std::uint32_t i = 0; i < 4 * kChunks; ++i) replace(data[t]);
    }

    const auto t0 = cb::Clock::now();
    alive.store(threads);
    for (int t = 0; t < threads; ++t) std::thread(generation, &data[t]).detach();
    std::this_thread::sleep_for(std::chrono::seconds(seconds));
    stop.store(true);
    for (auto& d : data) while (!d.finished.load()) std::this_thread::yield();
    const double ms = cb::ms_since(t0);
    while (alive.load()) std::this_thread::yield();
    std::this_thread::sleep_for(std::chrono::milliseconds(50));   // let the last threads finish exiting

    std::printf("RESULT bench=larson alloc=%s threads=%d respawn=%d ms=%.1f ops=%lld mops_per_s=%.3f generations=%lld rss_mb=%.1f check=ok\n",
                cb::alloc_name(), threads, int(respawn), ms, total_ops.load(), total_ops.load() / ms / 1000.0, generations.load(), cb::peak_rss_mb());
    std::fflush(stdout);
    _exit(0);   // the blocks are left to the OS, for every variant alike
}
