// common.hpp: what every concurrency benchmark here shares.
//
// Each benchmark is built three ways, picked with -DALLOC=...:
//   ALLOC_SYS    malloc and free. Run under glibc, or with mimalloc, jemalloc or tcmalloc
//                put in through LD_PRELOAD, the way bench/compare_malloc.sh does it.
//   ALLOC_HEAP   TopStack's HeapPool: heap_new and heap_delete, outside any Scope, so each
//                object lives until it is deleted, on whichever thread deletes it.
//   ALLOC_SCOPE  TopStack's stacks: make inside a Scope, freed all at once at the brace.
//                Only for benchmarks whose objects die in the order they were made.
//   ALLOC_SLOT   TopStack's SlotPool: a pool per size class that one thread at a time
//                owns. Every free goes back to the pool that made the object, on the
//                thread that holds that pool (larson hands pools on with each slice,
//                xmalloc sends objects back to the producer that made them).
//
// HeapPool keeps a pool per type, so a benchmark that asks for any size from min to max
// gets one type per 16 bytes (Blk<16>, Blk<32>, ...) and a table that picks the type.
// A real program would name its types and skip that lookup. malloc finds its size
// class with arithmetic, with no table call for the processor to guess.
//
// Every program prints one line:  RESULT <key>=<value> ...  that run.py reads.
#pragma once
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <array>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#if !defined(ALLOC_SYS) && !defined(ALLOC_HEAP) && !defined(ALLOC_SCOPE) && !defined(ALLOC_SLOT)
#define ALLOC_SYS 1
#endif

#if defined(ALLOC_HEAP) || defined(ALLOC_SCOPE)
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#endif
#if defined(ALLOC_SLOT)
#include <memory>
#include <tuple>
#include <topstack/slot_pool.hpp>
#include <topstack/stack_set.hpp>
#endif

namespace cb {

#if defined(ALLOC_SYS)
inline const char* alloc_name() { return "malloc"; }
#elif defined(ALLOC_HEAP)
inline const char* alloc_name() { return "heappool"; }
#elif defined(ALLOC_SLOT)
inline const char* alloc_name() { return "slotpool"; }
#else
inline const char* alloc_name() { return "scope"; }
#endif

// The same small, fast generator everywhere, so every variant does the same work.
struct Rng {
    std::uint64_t s;
    explicit Rng(std::uint64_t seed) : s(seed * 0x9E3779B97F4A7C15ull + 1) {}
    std::uint64_t next() { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s; }
    std::uint32_t below(std::uint32_t n) { return std::uint32_t((next() >> 11) % n); }
};

using Clock = std::chrono::steady_clock;
inline double ms_since(Clock::time_point t0) { return std::chrono::duration<double, std::milli>(Clock::now() - t0).count(); }

// Peak resident memory of this process, from the kernel.
inline double peak_rss_mb() {
    FILE* f = std::fopen("/proc/self/status", "r");
    if (!f) return 0;
    char line[256];
    long kb = 0;
    while (std::fgets(line, sizeof line, f))
        if (std::strncmp(line, "VmHWM:", 6) == 0) { kb = std::atol(line + 6); break; }
    std::fclose(f);
    return kb / 1024.0;
}

inline int arg_int(int argc, char** argv, int i, int def) { return argc > i ? std::atoi(argv[i]) : def; }

// ---- Objects of a size chosen at run time ------------------------------------------

#if defined(ALLOC_HEAP)
// The empty constructor leaves the bytes as they are, like malloc: with none,
// heap_new<Blk<N>>() would value-initialize, zeroing every block it hands out.
template <std::size_t N> struct alignas(16) Blk { Blk() {} unsigned char b[N]; };
constexpr std::size_t kClasses = 64;            // 16 .. 1024 bytes
constexpr std::size_t kMaxSize = kClasses * 16;
using AllocFn = void* (*)();
using FreeFn = void (*)(void*);
template <std::size_t K> void* alloc_k() { return topstack::heap_new<Blk<(K + 1) * 16>>(); }
template <std::size_t K> void free_k(void* p) { topstack::heap_delete(static_cast<Blk<(K + 1) * 16>*>(p)); }
template <std::size_t... K> constexpr auto alloc_table(std::index_sequence<K...>) { return std::array<AllocFn, sizeof...(K)>{alloc_k<K>...}; }
template <std::size_t... K> constexpr auto free_table(std::index_sequence<K...>) { return std::array<FreeFn, sizeof...(K)>{free_k<K>...}; }
inline constexpr auto kAlloc = alloc_table(std::make_index_sequence<kClasses>{});
inline constexpr auto kFree = free_table(std::make_index_sequence<kClasses>{});
inline std::size_t class_of(std::size_t n) { return n ? (n - 1) >> 4 : 0; }
inline void* obj_alloc(std::size_t n) {
    if (n > kMaxSize) { std::fprintf(stderr, "size %zu over %zu\n", n, kMaxSize); std::abort(); }
    return kAlloc[class_of(n)]();
}
inline void obj_free(void* p, std::size_t n) { kFree[class_of(n)](p); }
#elif defined(ALLOC_SLOT)
// A block of N bytes left as they are, like malloc's: SlotPool reuses a slot by
// assigning a new T to it, which here copies nothing.
template <std::size_t N> struct alignas(16) SBlk {
    SBlk() {}
    SBlk(SBlk&&) noexcept {}
    SBlk& operator=(SBlk&&) noexcept { return *this; }
    unsigned char b[N];
};
constexpr std::size_t kClasses = 64;            // 16 .. 1024 bytes
constexpr std::size_t kMaxSize = kClasses * 16;
constexpr std::size_t kPerSet = 20;             // a StackSet lends 63 buffers; a SlotPool takes 2 (3 with checks on)
template <class Seq> struct SlotPoolsOf;
template <std::size_t... K> struct SlotPoolsOf<std::index_sequence<K...>> {
    static std::unique_ptr<topstack::StackSet> new_set() {
        return std::make_unique<topstack::StackSet>(std::size_t(1) << 20, std::size_t(16) << 20);   // room for 16 MB a class; one holds a few hundred blocks
    }
    static_assert((kClasses + kPerSet - 1) / kPerSet == 4);
    std::unique_ptr<topstack::StackSet> sets[4] = {new_set(), new_set(), new_set(), new_set()};
    std::tuple<topstack::SlotPool<SBlk<(K + 1) * 16>>...> pools{*sets[K / kPerSet]...};
};
// One SlotPool per class. Only one thread at a time may use a SlotPools.
using SlotPools = SlotPoolsOf<std::make_index_sequence<kClasses>>;
inline thread_local SlotPools* t_slots = nullptr;   // the pools this thread uses now
using AllocFn = void* (*)(SlotPools&);
using FreeFn = void (*)(SlotPools&, void*);
template <std::size_t K> void* alloc_k(SlotPools& s) { return std::get<K>(s.pools).make(); }
template <std::size_t K> void free_k(SlotPools& s, void* p) { std::get<K>(s.pools).free(static_cast<SBlk<(K + 1) * 16>*>(p)); }
template <std::size_t... K> constexpr auto alloc_table(std::index_sequence<K...>) { return std::array<AllocFn, sizeof...(K)>{alloc_k<K>...}; }
template <std::size_t... K> constexpr auto free_table(std::index_sequence<K...>) { return std::array<FreeFn, sizeof...(K)>{free_k<K>...}; }
inline constexpr auto kAlloc = alloc_table(std::make_index_sequence<kClasses>{});
inline constexpr auto kFree = free_table(std::make_index_sequence<kClasses>{});
inline std::size_t class_of(std::size_t n) { return n ? (n - 1) >> 4 : 0; }
inline void* obj_alloc(std::size_t n) {
    if (n > kMaxSize) { std::fprintf(stderr, "size %zu over %zu\n", n, kMaxSize); std::abort(); }
    void* p = kAlloc[class_of(n)](*t_slots);
    if (!p) { std::fprintf(stderr, "SlotPool out of memory\n"); std::abort(); }
    return p;
}
inline void obj_free(void* p, std::size_t n) { kFree[class_of(n)](*t_slots, p); }
#else
// ALLOC_SYS (and, for the benchmarks that free one object at a time, the plain baseline).
inline void* obj_alloc(std::size_t n) { return std::malloc(n); }
inline void obj_free(void* p, std::size_t) { std::free(p); }
#endif

} // namespace cb
