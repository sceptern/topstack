#pragma once
#include <cstring>
#include <cstddef>
#include <cstdint>
#include <algorithm>
#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <cassert>
#include <bit>
#include <vector>
#include <type_traits>
#include <concepts>
#include <utility>
#include <topstack/heap_hook.hpp>

#if defined(_WIN32)
#  ifndef WIN32_LEAN_AND_MEAN
#    define WIN32_LEAN_AND_MEAN
#  endif
#  ifndef NOMINMAX
#    define NOMINMAX
#  endif
#  include <windows.h>
#else
#  include <sys/mman.h>
#  include <unistd.h>
#endif
#if defined(TOPSTACK_PREFAULT) && defined(__linux__)
#  include <cerrno>
#  include <liburing.h>
#endif

#if defined(_MSC_VER)
#  define TOPSTACK_SLOW_PATH __declspec(noinline)
#elif defined(__clang__) && defined(__x86_64__) && __clang_major__ >= 17
#  define TOPSTACK_SLOW_PATH [[gnu::noinline, gnu::cold, clang::preserve_all]]
#else
#  define TOPSTACK_SLOW_PATH [[gnu::noinline, gnu::cold]]
#endif

// For the few hot calls whose fast path is a handful of instructions (Stack::alloc,
// try_alloc, free_top): GCC and Clang at -O2 otherwise leave them as calls, which costs
// more than the work, and keep `align` from folding to a constant.
#if defined(_MSC_VER) && !defined(__clang__)
#  define TOPSTACK_HOT_INLINE __forceinline
#else
#  define TOPSTACK_HOT_INLINE [[gnu::always_inline]] inline
#endif

namespace topstack {

namespace os {

inline std::size_t page_size() {
#if defined(_WIN32)
    SYSTEM_INFO si; GetSystemInfo(&si); return si.dwPageSize;
#else
    return static_cast<std::size_t>(sysconf(_SC_PAGESIZE));
#endif
}

// Stacks live in windows: block_size bytes of address space starting at a multiple
// of block_size. Each window holds the data of several stacks, side by side, and the
// relay tables for all of them. Any address inside a stack finds the start of its
// window by masking off the low bits, which is how a Ref16 finds its relay tables.
// Only address space is reserved; memory is committed as parts get used.
inline constexpr std::size_t block_size = std::size_t(16) << 30;

inline std::uintptr_t block_of(const void* p) {
    return reinterpret_cast<std::uintptr_t>(p) & ~(block_size - 1);
}

// A lock for the rare, short work of handing out windows and slices. It is a spin lock,
// not std::mutex, whose error path (std::system_error) would pull much of the standard
// library into every program that uses a stack.
class SpinLock {
public:
    void lock() {
        while (held_.exchange(true, std::memory_order_acquire)) {
            while (held_.load(std::memory_order_relaxed)) {
            }
        }
    }
    void unlock() { held_.store(false, std::memory_order_release); }
private:
    std::atomic<bool> held_{false};
};
struct SpinHold {
    explicit SpinHold(SpinLock& l) : l_(l) { l_.lock(); }
    ~SpinHold() { l_.unlock(); }
    SpinHold(const SpinHold&) = delete;
    SpinHold& operator=(const SpinHold&) = delete;
    SpinLock& l_;
};

// Reserves block_size bytes at a multiple of block_size. Each new window is tried
// first just below the lowest one so far, so windows pack together; asking the OS for
// twice the size and trimming, as a fallback, leaves holes that a later request can't
// use, which would waste half the address space. Called only with the windows' lock held.
inline void* reserve_window() {
    static std::uintptr_t low = 0;
    const std::uintptr_t hint = low > block_size ? low - block_size : 0;
#if defined(_WIN32)
    if (hint) {
        if (void* p = VirtualAlloc(reinterpret_cast<void*>(hint), block_size, MEM_RESERVE, PAGE_NOACCESS)) {
            low = hint;
            return p;
        }
    }
    for (int attempt = 0; attempt < 16; ++attempt) {
        void* probe = VirtualAlloc(nullptr, 2 * block_size, MEM_RESERVE, PAGE_NOACCESS);
        if (!probe) return nullptr;
        std::uintptr_t a = (reinterpret_cast<std::uintptr_t>(probe) + block_size - 1) & ~(block_size - 1);
        VirtualFree(probe, 0, MEM_RELEASE);
        if (void* p = VirtualAlloc(reinterpret_cast<void*>(a), block_size, MEM_RESERVE, PAGE_NOACCESS)) {
            if (!low || a < low) low = a;
            return p;
        }
    }
    return nullptr;
#else
    const int flags = MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE;
    if (hint) {
        int fixed = 0;
#  ifdef MAP_FIXED_NOREPLACE
        fixed = MAP_FIXED_NOREPLACE;
#  endif
        void* p = mmap(reinterpret_cast<void*>(hint), block_size, PROT_NONE, flags | fixed, -1, 0);
        if (p != MAP_FAILED) {
            if (reinterpret_cast<std::uintptr_t>(p) == hint) {
                low = hint;
                return p;
            }
            munmap(p, block_size);   // an old kernel took the hint as a hint only
        }
    }
    void* p = mmap(nullptr, 2 * block_size, PROT_NONE, flags, -1, 0);
    if (p == MAP_FAILED) return nullptr;
    std::uintptr_t start = reinterpret_cast<std::uintptr_t>(p);
    std::uintptr_t a = (start + block_size - 1) & ~(block_size - 1);
    if (a > start) munmap(p, a - start);
    std::uintptr_t end = start + 2 * block_size;
    if (end > a + block_size) munmap(reinterpret_cast<void*>(a + block_size), end - (a + block_size));
    if (!low || a < low) low = a;
    return reinterpret_cast<void*>(a);
#endif
}
inline bool commit(void* p, std::size_t bytes) {
#if defined(_WIN32)
    return VirtualAlloc(p, bytes, MEM_COMMIT, PAGE_READWRITE) != nullptr;
#else
    return mprotect(p, bytes, PROT_READ | PROT_WRITE) == 0;
#endif
}

// Huge pages (2 MB, Linux): far fewer page-table lookups when walking big data, often
// 10-40% faster on data of hundreds of MB. A stack asks for them from huge_from up,
// unless TOPSTACK_NO_HUGE_PAGES is defined, and opts out below that and in its relay
// tables, as Goose's runtime does, so a small stack never takes a whole 2 MB page even
// where the system gives huge pages to everything. Elsewhere these do nothing.
inline constexpr std::size_t huge_from = std::size_t(2) << 20;

inline void advise_huge(void* p, std::size_t bytes, bool on) {
#if defined(__linux__) && defined(MADV_HUGEPAGE) && defined(MADV_NOHUGEPAGE)
    madvise(p, bytes, on ? MADV_HUGEPAGE : MADV_NOHUGEPAGE);
#else
    (void)p; (void)bytes; (void)on;
#endif
}

#if defined(TOPSTACK_PREFAULT) && defined(__linux__)
// Prefaulting (opt-in, Linux, link with -luring). The first write to each new 4 KB
// page stops the program while the kernel zeroes and maps it. With TOPSTACK_PREFAULT,
// a stack that has grown past prefault_from asks the kernel, through io_uring, to do
// that for a window ahead of its top on a kernel worker thread, while the program
// goes on. Only where pages are 4 KB: with huge pages there are 512 times fewer
// faults, and prefaulting would only use more memory.
#  ifndef MADV_POPULATE_WRITE
#    define MADV_POPULATE_WRITE 23
#  endif
#  ifndef TOPSTACK_PREFAULT_WINDOW
#    define TOPSTACK_PREFAULT_WINDOW (std::size_t(8) << 20)
#  endif
inline constexpr std::size_t prefault_from = std::size_t(1) << 20;

inline std::size_t prefault_window(std::size_t top) {
    return std::clamp(top / 8, prefault_from, std::size_t(TOPSTACK_PREFAULT_WINDOW));
}

// Whether stacks use 4 KB pages: built without huge pages, or the system has
// transparent huge pages switched off.
inline bool small_pages() {
#  ifdef TOPSTACK_NO_HUGE_PAGES
    return true;
#  else
    static const bool never = [] {
        std::FILE* f = std::fopen("/sys/kernel/mm/transparent_hugepage/enabled", "r");
        if (!f) return true;
        char line[128] = {};
        bool off = std::fgets(line, sizeof line, f) && std::strstr(line, "[never]");
        std::fclose(f);
        return off;
    }();
    return never;
#  endif
}


class Prefaulter {
public:
    static Prefaulter* of_this_thread() {
        if (gone()) return nullptr;
        static thread_local Prefaulter p;
        return p.ok_ ? &p : nullptr;
    }
    static void drain_this_thread() {
        if (Prefaulter* p = made()) p->reap(true);
    }
    void populate(void* p, std::size_t bytes) {
        reap(false);
        if (inflight_ >= 32) reap(true);
        io_uring_sqe* s = io_uring_get_sqe(&ring_);
        if (!s) return;
        io_uring_prep_madvise(s, p, bytes, MADV_POPULATE_WRITE);
        if (io_uring_submit(&ring_) == 1) ++inflight_;
    }

private:
    io_uring ring_;
    unsigned inflight_ = 0;
    bool ok_ = false;

    Prefaulter() {
        ok_ = io_uring_queue_init(64, &ring_, 0) == 0;
        if (ok_) made() = this;
    }
    ~Prefaulter() {
        if (ok_) {
            reap(true);
            io_uring_queue_exit(&ring_);
        }
        made() = nullptr;
        gone() = true;
    }
    static Prefaulter*& made() { static thread_local Prefaulter* p = nullptr; return p; }
    static bool& gone() { static thread_local bool g = false; return g; }

    void reap(bool block) {
        while (inflight_) {
            io_uring_cqe* c;
            int r = block ? io_uring_wait_cqe(&ring_, &c) : io_uring_peek_cqe(&ring_, &c);
            if (r == -EINTR) continue;
            if (r != 0) return;
            io_uring_cqe_seen(&ring_, c);
            --inflight_;
        }
    }
};
#endif

inline void decommit(void* p, std::size_t bytes) {
#if defined(_WIN32)
    VirtualFree(p, bytes, MEM_DECOMMIT);
#else
    madvise(p, bytes, MADV_DONTNEED);
    mprotect(p, bytes, PROT_NONE);
#endif
}

// Gives back the memory of whole pages in [p, p + bytes), which read as zeros after,
// and keeps them committed (unlike decommit). Unlike writing zeros, it touches nothing.
inline void discard(void* p, std::size_t bytes) {
#if defined(_WIN32)
    VirtualFree(p, bytes, MEM_DECOMMIT);
    VirtualAlloc(p, bytes, MEM_COMMIT, PAGE_READWRITE);
#else
    madvise(p, bytes, MADV_DONTNEED);
#endif
}

inline void release_window(void* p) {
#if defined(_WIN32)
    VirtualFree(p, 0, MEM_RELEASE);
#else
    munmap(p, block_size);
#endif
}

} // namespace os


namespace relay {
    // A window starts with its data area, regions of 64 KB shared out among stacks, then
    // one record per region, then each region's 32 dense relay entries, then each
    // region's big relay table (32768 entries, committed when first needed). Every table
    // is at a fixed place in the window, so a Ref16 finds its entry with a mask and sums.
    inline constexpr std::size_t max_data    = std::size_t(2) << 30;   // per stack
    inline constexpr unsigned    region_bits = 16;
    inline constexpr std::size_t region_size = std::size_t(1) << region_bits;
    inline constexpr std::size_t max_color   = std::size_t(1) << 20;
    inline constexpr std::size_t regions     = 52352;
    inline constexpr std::size_t span        = regions << region_bits;  // the data area
    inline constexpr std::size_t slots       = 32768;
    inline constexpr std::size_t dense_slots = 32;

    struct Entry {
        std::uint32_t target;
        std::uint16_t link_pos;
        std::uint16_t unused;
    };
    // One per region: how many relay slots are in use; the n regions from first on that
    // belong to the stack owning the region, as region numbers (address >> 16), so a
    // link's target must be in [first, first + n); tag, the region's own number; and the
    // stack, for Link8. A stack's first record is written when it takes its regions, the
    // others the first time a far link is set there (relay::adopt), so a stack touches
    // one record page however large it is, and more only where it has far links. A
    // record not written yet is all zeros. A link that isn't on a stack at all (on the
    // heap, say) finds a record that isn't one, whose tag won't match, so the link is
    // refused before anything is written. Windows are below 2^48, so region numbers fit
    // in 32 bits, and 0 is no window's region. 32 bytes, so none crosses a cache line.
    struct Rec {
        std::uint32_t count;
        std::uint32_t tag;
        std::uint32_t first;
        std::uint32_t n;
        void* owner;
        std::uint64_t unused;
    };
    static_assert(sizeof(Rec) == 32);

    inline constexpr std::size_t align64k(std::size_t n) { return (n + 0xFFFF) & ~std::size_t(0xFFFF); }
    inline constexpr std::size_t recs_at   = span;
    inline constexpr std::size_t dense_at  = align64k(recs_at + regions * sizeof(Rec));
    inline constexpr std::size_t big_at    = align64k(dense_at + regions * dense_slots * sizeof(Entry));
    inline constexpr std::size_t big_bytes = slots * sizeof(Entry);
    static_assert(big_at + regions * big_bytes <= os::block_size);
    static_assert(span <= (std::size_t(1) << 32));                    // Entry::target is 32 bits
    static_assert(align64k(max_data + max_color) <= span);

    inline Rec* recs(std::uintptr_t block) {
        return reinterpret_cast<Rec*>(block + recs_at);
    }
    TOPSTACK_HOT_INLINE Entry& entry(std::uintptr_t block, std::size_t region, std::size_t i) {
        if (i < dense_slots) {
            return reinterpret_cast<Entry*>(block + dense_at)[region * dense_slots + i];
        }
        return reinterpret_cast<Entry*>(block + big_at + region * big_bytes)[i];
    }
    inline bool commit_big(std::uintptr_t block, std::size_t region) {
        return os::commit(reinterpret_cast<void*>(block + big_at + region * big_bytes), big_bytes);
    }
    inline void freed(std::uintptr_t block, std::size_t new_top, std::size_t old_top) {
        if (old_top <= new_top) return;
        std::size_t first = (new_top + region_size - 1) >> region_bits;
        std::size_t last  = (old_top - 1) >> region_bits;
        Rec* c = recs(block);
        for (std::size_t r = first; r <= last; ++r) {
            if (c[r].count) c[r].count = 0;   // only where links were: the rest stays untouched
        }
    }

    namespace detail {
        // The windows made so far. Each keeps its free regions as runs: a free region's
        // record has tag 0 (so no link can be set there), the first record of a run holds
        // its length (n) and the next and previous runs of the window's list (count and
        // first), and the last record holds its length too, so a freed slice finds the
        // runs on either side and merges with them in a few steps.
        inline constexpr std::uint32_t none = 0xFFFFFFFFu;
        struct Window {
            std::uintptr_t base;
            Window* next;
            std::uint32_t used;       // regions in stacks
            std::uint32_t head;       // first free run below top, or none
            std::uint32_t max_free;   // no free run is longer than this
            std::uint32_t top;        // regions from here on were never taken, or were all given back
        };
        struct Windows {
            os::SpinLock lock;
            Window* list = nullptr;
        };
        // Constant-initialized and never destroyed, so stacks may outlive other statics.
        constinit inline Windows windows;
        // One bit for each 16 GB range below 2^47: whether it is a window now. A link is
        // checked against this before its range's records are read, so a link that isn't
        // on any stack (on the heap, say) is refused, not a fault.
        inline constexpr std::size_t max_windows = std::size_t(1) << (47 - 34);
        constinit inline std::atomic<std::uint64_t> is_window[max_windows / 64] = {};
        inline void mark_window(std::uintptr_t block, bool on) {
            const std::size_t i = block >> 34;
            const std::uint64_t bit = std::uint64_t(1) << (i & 63);
            if (on) is_window[i >> 6].fetch_or(bit, std::memory_order_relaxed);
            else is_window[i >> 6].fetch_and(~bit, std::memory_order_relaxed);
        }
        inline bool window_at(std::uintptr_t block) {
            const std::uintptr_t w = block >> 34;
            return w < max_windows && ((is_window[w >> 6].load(std::memory_order_relaxed) >> (w & 63)) & 1);
        }
        // How many stacks have given their regions back: until the next one does, a slice
        // that was found to belong to a stack still does.
        constinit inline std::atomic<std::uint64_t> given{1};
    }
    static_assert(os::block_size == std::size_t(1) << 34);

#if !defined(NDEBUG) || defined(TOPSTACK_CHECKED_REFS)
    inline constexpr bool check_windows = true;
#else
    inline constexpr bool check_windows = false;
#endif

    // Whether self and target are on the same stack, where block = os::block_of(self):
    // both in that 16 GB range, self's region one that a stack has taken, and target in
    // that stack's regions. Nothing is written for a link that fails this.
    //
    // Reading self's record needs no check that self is in the data area: the records,
    // and dense tables are committed for a whole window, and any region of the
    // range indexes within them (past the records, the tag won't match). For a link
    // that isn't on any stack (on the heap, say), the range may be no window at all:
    // with checked links (TOPSTACK_CHECKED_REFS, or any build without NDEBUG) the
    // window map refuses it first, a rule violation like any other; otherwise the
    // record read finds no matching tag (a rule violation) or faults, where nothing is
    // mapped. Either way the program stops before anything is written. (Today's single
    // stack per block wrote its relay tables 4 GB past such a link when it sat in the
    // first 2 GB of its range.) The map costs about half a nanosecond a far link, so
    // release builds leave it out.
    TOPSTACK_HOT_INLINE bool same_stack(std::uintptr_t block, std::uintptr_t self, std::uintptr_t target) {
        if (os::block_of(reinterpret_cast<void*>(target)) != block) return false;
        if constexpr (check_windows) {
            const std::uintptr_t w = block >> 34;
            if (w >= detail::max_windows ||
                !((detail::is_window[w >> 6].load(std::memory_order_relaxed) >> (w & 63)) & 1)) {
                return false;
            }
        }
        const Rec& rec = recs(block)[(self - block) >> region_bits];
        return rec.tag == static_cast<std::uint32_t>(self >> region_bits) &&
               (target >> region_bits) - rec.first < rec.n;
    }
    static_assert(recs_at + (os::block_size >> region_bits) * sizeof(Rec) <= big_at);

    struct Slice {
        std::uintptr_t block;
        std::uint32_t first;
    };

    // Writes the records of regions [from, to) (window region numbers) of the stack
    // whose n regions start at window region first.
    inline void write_recs(std::uintptr_t block, std::uint32_t first, std::uint32_t n,
                           std::uint32_t from, std::uint32_t to, void* owner) {
        Rec* c = recs(block);
        const auto base_region = static_cast<std::uint32_t>(block >> region_bits);
        for (std::uint32_t r = from; r < to; ++r) {
            c[r] = {0, base_region + r, base_region + first, n, owner, 0};
        }
    }

    namespace detail {
        // Zeros [b, e): the whole pages by giving their memory back, the ends by writing.
        inline void clear(void* begin, void* end) {
            const std::size_t page = os::page_size();
            auto b = reinterpret_cast<std::uintptr_t>(begin), e = reinterpret_cast<std::uintptr_t>(end);
            const std::uintptr_t pb = (b + page - 1) & ~(page - 1), pe = e & ~(page - 1);
            if (pb >= pe) {
                std::memset(begin, 0, e - b);
                return;
            }
            std::memset(begin, 0, pb - b);
            os::discard(reinterpret_cast<void*>(pb), pe - pb);
            std::memset(reinterpret_cast<void*>(pe), 0, e - pe);
        }
        inline void link_run(Window* w, std::uint32_t a, std::uint32_t len) {
            Rec* c = recs(w->base);
            c[a] = {w->head, 0, none, len, nullptr, 0};
            if (w->head != none) c[w->head].first = a;
            w->head = a;
            if (len > 1) c[a + len - 1] = {0, 0, 0, len, nullptr, 0};
            if (len > w->max_free) w->max_free = len;
        }
        inline void unlink_run(Window* w, std::uint32_t a) {
            Rec* c = recs(w->base);
            const std::uint32_t next = c[a].count, prev = c[a].first;
            if (prev != none) c[prev].count = next; else w->head = next;
            if (next != none) c[next].first = prev;
        }
        // The first region of n free ones in w, taken out of its free runs, or none.
        inline std::uint32_t take_run(Window* w, std::uint32_t n) {
            Rec* c = recs(w->base);
            std::uint32_t longest = 0;
            for (std::uint32_t a = w->head; a != none; a = c[a].count) {
                const std::uint32_t len = c[a].n;
                if (len >= n) {
                    unlink_run(w, a);
                    // A taken region's record stays all zeros until its stack writes it,
                    // so the run's old tail must not stay behind looking like one.
                    if (len > 1) c[a + len - 1] = Rec{};
                    if (len > n) link_run(w, a + n, len - n);
                    w->used += n;
                    return a;
                }
                if (len > longest) longest = len;
            }
            // The untouched regions above top: taking them writes no free-run records.
            if (regions - w->top >= n) {
                const std::uint32_t a = w->top;
                w->top += n;
                w->used += n;
                return a;
            }
            w->max_free = std::max<std::uint32_t>(longest, static_cast<std::uint32_t>(regions - w->top));
            return none;
        }
    }

    // Finds n free regions in a window, making a window if none has room, and gives
    // them to owner. block is 0 if the address space is used up.
    inline Slice take_slice(std::uint32_t n, void* owner) {
        detail::Windows& g = detail::windows;
        Slice got{0, 0};
        {
            os::SpinHold hold(g.lock);
            for (detail::Window* w = g.list; w; w = w->next) {
                if (w->max_free < n) continue;
                const std::uint32_t a = detail::take_run(w, n);
                if (a != detail::none) {
                    got = {w->base, a};
                    break;
                }
            }
            if (!got.block) {
                void* p = os::reserve_window();
                if (!p) return got;
                const auto b = reinterpret_cast<std::uintptr_t>(p);
                // try_alloc's fast path relies on stacks ending well below the top of the
                // address space; Ref16's checks rely on windows being below 2^48.
                if ((b + os::block_size) >> 47 || b == 0 ||
                    !os::commit(reinterpret_cast<void*>(b + recs_at), big_at - recs_at)) {
                    os::release_window(p);
                    return got;
                }
                os::advise_huge(p, os::block_size, false);
                detail::mark_window(b, true);
                auto* w = new detail::Window{b, g.list, 0, detail::none,
                                             static_cast<std::uint32_t>(regions), 0};
                g.list = w;
                got = {b, detail::take_run(w, n)};
            }
            // The slice's first record is written now, under the lock; the rest when a
            // far link is first set in their region (adopt). Until then they stay all
            // zeros: tag 0, so no link can be set there, and n 0, so a slice given back
            // just after this one doesn't take it for a free run.
            write_recs(got.block, got.first, n, got.first, got.first + 1, owner);
        }
        return got;
    }

    // Gives a stack's regions back: their memory, their relay tables and their records.
    // Gives back n regions from first on.
    inline void give_slice(std::uintptr_t block, std::uint32_t first, std::uint32_t n) {
        os::decommit(reinterpret_cast<void*>(block + (std::size_t(first) << region_bits)),
                     std::size_t(n) << region_bits);
        os::advise_huge(reinterpret_cast<void*>(block + (std::size_t(first) << region_bits)),
                        std::size_t(n) << region_bits, false);
        os::decommit(reinterpret_cast<void*>(block + big_at + first * big_bytes), n * big_bytes);
        detail::Windows& g = detail::windows;
        os::SpinHold hold(g.lock);
        detail::given.fetch_add(1, std::memory_order_relaxed);
        Rec* c = recs(block);
        Entry* d = reinterpret_cast<Entry*>(block + dense_at);
        // Only what the stack wrote is cleared, so it touches no more memory going than
        // it did while it lived. Its written records are the first few (see adopt).
        std::uint32_t written = 0;
        while (written < n && c[first + written].tag) ++written;
        for (std::uint32_t r = first; r < first + written; ++r) {
            if (c[r].count) {
                std::memset(d + std::size_t(r) * dense_slots, 0,
                            std::min<std::size_t>(c[r].count, dense_slots) * sizeof(Entry));
            }
        }
        detail::clear(c + first, c + first + written);   // tag 0: no link may be set here
        detail::Window** at = &g.list;
        while ((*at)->base != block) at = &(*at)->next;
        detail::Window* w = *at;
        std::uint32_t a = first, len = n;
        if (a > 0 && c[a - 1].tag == 0 && c[a - 1].n != 0) {  // a free run ends just before
            const std::uint32_t before = c[a - 1].n;
            a -= before;
            len += before;
            detail::unlink_run(w, a);
        }
        if (first + n < w->top && c[first + n].tag == 0 && c[first + n].n != 0) {   // one starts just after
            const std::uint32_t after = c[first + n].n;
            detail::unlink_run(w, first + n);
            c[first + n] = Rec{};
            len += after;
        }
        if (a != first) c[first - 1] = Rec{};
        if (a + len == w->top) {   // back into the untouched part, with no records
            c[a] = Rec{};
            w->top = a;
            w->max_free = std::max<std::uint32_t>(w->max_free, static_cast<std::uint32_t>(regions - a));
        } else {
            detail::link_run(w, a, len);
        }
        w->used -= n;
        if (w->used == 0 && (g.list != w || w->next)) {   // keep one window for the next stack
            *at = w->next;
            detail::mark_window(block, false);
            os::release_window(reinterpret_cast<void*>(block));
            delete w;
        }
    }

    // Called when a far link is set in a region whose record isn't written yet: writes
    // the records of the region's stack up to that region, and says whether there was
    // one. A stack's written records are always its first few, so the stack is the one
    // whose last written record is the nearest one before the region, if the region is
    // among its regions. Each record is written (and walked over) once in a stack's
    // life. The window map makes sure that block is a window before anything is read.
    TOPSTACK_SLOW_PATH inline bool adopt(std::uintptr_t block, std::uintptr_t self) {
        const std::size_t r = (self - block) >> region_bits;
        const std::uintptr_t w = block >> 34;
        if (r >= regions || w >= detail::max_windows) return false;
        os::SpinHold hold(detail::windows.lock);
        if (!((detail::is_window[w >> 6].load(std::memory_order_relaxed) >> (w & 63)) & 1)) return false;
        Rec* c = recs(block);
        if (c[r].tag) return true;   // written meanwhile (or the caller's check failed on the target)
        std::size_t i = r;
        while (i > 0 && !c[i].tag && !c[i].n) --i;
        const Rec& last = c[i];
        const auto base_region = static_cast<std::uint32_t>(block >> region_bits);
        if (!last.tag || base_region + std::uint32_t(r) - last.first >= last.n) return false;
        write_recs(block, last.first - base_region, last.n, static_cast<std::uint32_t>(i + 1),
                   static_cast<std::uint32_t>(r + 1), last.owner);
        return true;
    }

    // For the checks of plain Refs, which hold no slot and so have no use for records:
    // whether a link at self may lead to target. If either is in a window, both have to be
    // in the regions of one stack. (Two stacks can be less than 2 GB apart in a window, so
    // the distance alone doesn't tell.) Threads may set Refs in one stack at once, so
    // this only reads, under the lock, and each thread remembers the last stack it found.
    TOPSTACK_SLOW_PATH inline bool find_slice(std::uintptr_t block, std::uintptr_t self,
                                              std::uint32_t& first, std::uint32_t& n) {
        const std::size_t r = (self - block) >> region_bits;
        if (r >= regions) return false;
        os::SpinHold hold(detail::windows.lock);
        if (!detail::window_at(block)) return false;
        const Rec* c = recs(block);
        std::size_t i = r;
        while (i > 0 && !c[i].tag && !c[i].n) --i;   // as in adopt: the last record written
        const auto region = static_cast<std::uint32_t>(self >> region_bits);
        if (!c[i].tag || region - c[i].first >= c[i].n) return false;
        first = c[i].first;
        n = c[i].n;
        return true;
    }
    inline bool one_stack(std::uintptr_t self, std::uintptr_t target) {
        const std::uintptr_t block = self & ~(os::block_size - 1);
        const std::uintptr_t other = target & ~(os::block_size - 1);
        if (!detail::window_at(block) && !detail::window_at(other)) return true;   // not on any stack
        if (block != other) return false;
        static thread_local struct { std::uint64_t given; std::uint32_t first, n; } last = {0, 0, 0};
        const std::uint64_t now = detail::given.load(std::memory_order_relaxed);
        if (last.given != now || (self >> region_bits) - last.first >= last.n) {
            if (!find_slice(block, self, last.first, last.n)) {
                last.given = 0;
                return false;
            }
            last.given = now;
        }
        return (target >> region_bits) - last.first < last.n;
    }
}

enum class CreateError { Ok, ZeroSize, SizeTooLarge, ZeroCommitStep, ReserveFailed };

class Stack;

struct [[nodiscard]] CreateResult {
    std::unique_ptr<Stack> stack;
    CreateError error;
};

inline const char* to_string(CreateError error) {
    switch (error) {
        case CreateError::Ok:           return "ok";
        case CreateError::ZeroSize: return "stack reservation of size 0!"
                                              "create the stack with a non zero size";
        case CreateError::SizeTooLarge: return "size too large";
        case CreateError::ZeroCommitStep: return "no step";
        case CreateError::ReserveFailed: return "reserve failed";
    }
    return "unknown error";
}

enum class AllocError { Ok, OutOfReserve, CommitFailed, InvalidAlignment };

struct AllocResult {
    void* ptr;
    AllocError error;
};

inline const char* to_string(AllocError error) {
    switch (error) {
        case AllocError::Ok:           return "ok";
        case AllocError::OutOfReserve: return "stack reservation exhausted; "
                                              "create the stack with a larger reserve_bytes";
        case AllocError::CommitFailed: return "commit failed";
        case AllocError::InvalidAlignment: return "alignment must be a nonzero power of two";
    }
    return "unknown error";
}

struct Note {
    void* object;
    void (*destroy)(void*);
};

template <class T>
struct MakeResult {
    T* ptr;
    AllocError error;
};

[[noreturn]] inline void rule_violation(const char* message) {
    std::fprintf(stderr, "topstack rule violation: %s\n", message);
    std::abort();
}

namespace detail {
struct AllocationFit {
    std::uintptr_t padding;
    std::uintptr_t consumed;
    bool fits;
};

// remaining is measured from address to the end of the relevant mapped range.
// For power-of-two alignments, masking the unsigned negation gives the padding.
constexpr AllocationFit allocation_fit(std::uintptr_t address, std::uintptr_t remaining,
                                       std::uintptr_t bytes, std::uintptr_t align) {
    const auto padding = (std::uintptr_t{0} - address) & (align - 1);
    if (padding > remaining || bytes > remaining - padding) {
        return {0, 0, false};
    }
    return {padding, padding + bytes, true};
}

// Stack::try_alloc's fast path handles alignments up to fast_align_max and sizes up to
// fast_bytes_max with plain sums. Stack::create refuses a block that ends within
// fast_slack of the top of the address space, so those sums cannot wrap. Anything
// larger goes to the slow path, which uses allocation_fit.
inline constexpr std::size_t fast_align_max = 4096;
inline constexpr std::size_t fast_bytes_max = std::size_t(1) << 32;
inline constexpr std::uintptr_t fast_slack = fast_align_max + fast_bytes_max;
} // namespace detail

template <class T, bool Nullable> class BasicLink8;

class Stack {
    template <class T> friend class GrowBuf;
    template <class T, bool Nullable> friend class BasicLink8;
    public:
        struct Mark {
            std::size_t top_;
            std::size_t notes;
            const Stack* owner;
        };
    private:
        char* cur_ = nullptr;
        char* lim_ = nullptr;

        char* base_;
        std::size_t committed_;
        std::size_t limit_;
        std::size_t commit_step_;
        std::uint32_t first_region_ = 0;   // where its regions start in its window
        std::uint32_t regions_ = 0;        // how many it has; 0 before create gives it any
#if defined(TOPSTACK_PREFAULT) && defined(__linux__)
        std::size_t soft_ = SIZE_MAX;
        std::size_t pf_end_ = 0;
#endif
        static constexpr std::size_t max_commit_jump = std::size_t(64) << 20;
        std::vector<Note> notes_;
    public:
        inline static CreateResult create(std::size_t reserve_bytes = std::size_t(2) << 30, std::size_t commit_step = std::size_t(64) << 10);
        inline ~Stack();
        Stack(const Stack&) = delete;
        Stack& operator=(const Stack&) = delete;

        [[nodiscard]] TOPSTACK_HOT_INLINE AllocResult try_alloc(std::size_t bytes, std::size_t align=alignof(std::max_align_t));
        [[nodiscard]] TOPSTACK_HOT_INLINE void* alloc(std::size_t bytes, std::size_t align=alignof(std::max_align_t));

        std::size_t used() const { return current_top(); }
        std::size_t committed() const {return committed_;}
        std::size_t reserved() const {return limit_;};
        std::size_t commit_step() const { return commit_step_; }
        // How far past the start of its first 64 KB region the stack's data starts.
        std::size_t color() const {
            return static_cast<std::size_t>(reinterpret_cast<std::uintptr_t>(base_) - os::block_of(base_) -
                                            (std::size_t(first_region_) << relay::region_bits));
        }
         [[nodiscard]] Mark mark() const { return {current_top(), notes_.size(), this}; }
        std::size_t note_count() const { return notes_.size(); }
        const void* base() const { return base_; }
        bool growing() const { return grower_ != nullptr; }
        void add_cleanup(void* object, void (*destroy)(void*)) { notes_.push_back({object, destroy}); }
        // A Scope's closing brace. Usually there is little to undo: no cleanups to run, no
        // GrowBuf growing, at most 64 KB to free. That case is a few instructions, inline, and
        // resets a relay count as free_top does. Everything else, and every misuse, goes to
        // rewind_slow, which checks it all again.
        TOPSTACK_HOT_INLINE void rewind(const Mark& m) {
            const std::size_t freed = static_cast<std::size_t>(cur_ - base_) - m.top_;   // huge if m is ahead
            if (!grower_ && m.owner == this && freed <= (std::size_t(1) << relay::region_bits) &&
                notes_.size() == m.notes) [[likely]] {
                char* const to = cur_ - freed;
                reset_relay_count(to);
                #ifndef NDEBUG
                    std::memset(to, 0xDD, freed);
                #endif
                cur_ = to;
                return;
            }
            rewind_slow(m);
        }
        // Freeing the top few bytes is the common case (a pop), so it skips rewind's general
        // checks: no GrowBuf may be growing, and at most 64 KB may be freed, which can reach
        // at most one 64 KB region start. That region is then wholly free, so its relay
        // count is reset, as rewind's relay::freed would. Everything else goes to rewind.
        TOPSTACK_HOT_INLINE bool free_top(void* p, std::size_t bytes) {
            const auto a = reinterpret_cast<std::uintptr_t>(p);
            const auto e = reinterpret_cast<std::uintptr_t>(cur_);
            if (!grower_ && a >= reinterpret_cast<std::uintptr_t>(base_) && e - a == bytes &&
                bytes <= (std::size_t(1) << relay::region_bits)) [[likely]] {
                reset_relay_count(static_cast<char*>(p));
                #ifndef NDEBUG
                    std::memset(p, 0xDD, bytes);
                #endif
                cur_ = static_cast<char*>(p);
                return true;
            }
            return free_top_slow(p, bytes);
        }
        template <class T, class... Args>
        [[nodiscard]] MakeResult<T> try_make(Args&&... args) {
            AllocResult r = try_alloc(sizeof(T), alignof(T));
            if (!r.ptr) {
                return {nullptr, r.error};
            }

            T* obj = new (r.ptr) T(std::forward<Args>(args)...);
            if constexpr (!std::is_trivially_destructible_v<T>) {
                try {
                    add_cleanup(obj,  [](void* p) { static_cast<T*>(p)->~T(); });
                } catch (...) {
                    obj->~T();
                    throw;
                }
            }
            return {obj, AllocError::Ok};
        }
        template<class T, class... Args>
        [[nodiscard]] T* make(Args&&... args) {
            return try_make<T>(std::forward<Args>(args)...).ptr;
        }
        template<class T>
        requires std::is_trivially_destructible_v<T>
        [[nodiscard]] MakeResult<T> try_make_array(std::size_t n) {
            if (n > SIZE_MAX / sizeof(T)) {
                return {nullptr, AllocError::OutOfReserve};
            }
            AllocResult r = try_alloc(n * sizeof(T), alignof(T));
            if (!r.ptr) {
                return {nullptr, r.error};
            }
            T* first = static_cast<T*>(r.ptr);
            std::uninitialized_default_construct_n(first, n);
            return {first, AllocError::Ok};
        }
        template<class T>
        requires std::is_trivially_destructible_v<T>
        [[nodiscard]] T* make_array(std::size_t n) {
            return try_make_array<T>(n).ptr;
        }
    private:
        inline Stack(char* base, std::size_t reserved, std::size_t step);
        inline void rewind_slow(const Mark& m);
        // Before the top moves down to `to`, by at most 64 KB: if that frees the start of a
        // 64 KB region, the region is wholly free, so its relay count goes back to 0.
        TOPSTACK_HOT_INLINE void reset_relay_count(const char* to) {
            const auto a = reinterpret_cast<std::uintptr_t>(to);
            const auto e = reinterpret_cast<std::uintptr_t>(cur_);
            if (((a - 1) >> relay::region_bits) != ((e - 1) >> relay::region_bits)) [[unlikely]] {
                const std::uintptr_t block = os::block_of(base_);
                relay::recs(block)[(e - 1 - block) >> relay::region_bits].count = 0;
            }
        }
        TOPSTACK_SLOW_PATH bool free_top_slow(void* p, std::size_t bytes) {
            const auto address = reinterpret_cast<std::uintptr_t>(p);
            const auto base = reinterpret_cast<std::uintptr_t>(base_);
            if (address < base) return false;
            const auto offset = address - base;
            const auto current = current_top();
            if (offset > current || bytes != current - offset) return false;
            rewind({offset, notes_.size(), this});
            return true;
        }
        std::size_t top() const { return static_cast<std::size_t>(cur_ - base_); }
        void set_top(std::size_t t) { cur_ = base_ + t; }
        std::size_t current_top() const {
            return grower_ ? static_cast<std::size_t>(grower_->end - base_) : top();
        }
        inline void reclaim_top() {
            if (grower_) {
                cur_ = grower_->end;
                grower_->cap = grower_->end;
                grower_ = nullptr;
                lim_ = base_ + usable();
            }
        }
        std::size_t usable() const {
            #if defined(TOPSTACK_PREFAULT) && defined(__linux__)
                return std::min(committed_, soft_);
            #else
                return committed_;
            #endif
        }

        bool advance(std::size_t end) {
            if (end > committed_ && !commit_through(end)) {
                return false;
            }
            #if defined(TOPSTACK_PREFAULT) && defined(__linux__)
            if (end > soft_) {
                prefault_ahead(end);
            }
            #endif
            return true;
        }
        #if defined(TOPSTACK_PREFAULT) && defined(__linux__)
        void prefault_ahead(std::size_t end) {
            std::size_t w = os::prefault_window(end);
            std::size_t page = std::size_t(4) << 10;
            std::size_t want = std::min((end + w + page - 1) / page * page, limit_);
            if (want > committed_ && !commit_through(want)) {
                want = committed_;
            }
            std::size_t from = std::max(pf_end_, (end + page - 1) / page * page);
            if (want > from) {
                if (os::Prefaulter* p = os::Prefaulter::of_this_thread()) {
                    p->populate(base_ + from, want - from);
                }
            }
            pf_end_ = std::max(pf_end_, want);
            soft_ = end + w / 2;
            if (!grower_) {
                lim_ = base_ + usable();
            }
        }
        #endif

        bool commit_through(std::size_t end) {
            std::size_t grow = std::min(std::max(committed_, commit_step_), max_commit_jump);
            std::size_t want = std::max(end, committed_ + grow);
            std::size_t new_committed;
            if (want >= limit_ || limit_ - want < commit_step_) {
                new_committed = limit_;
            } else {
                new_committed = (want + commit_step_ - 1) / commit_step_ * commit_step_;
            }
            if (!os::commit(base_ + committed_, new_committed - committed_)) {
                return false;
            }
#ifndef TOPSTACK_NO_HUGE_PAGES
            // Huge pages from huge_from up, asked for only once the stack gets there:
            // marking the range at create would split the window's mapping for the many
            // stacks that never grow that far.
            if (committed_ <= os::huge_from && new_committed > os::huge_from) {
                os::advise_huge(base_ + os::huge_from, limit_ - os::huge_from, true);
            }
#endif
            committed_ = new_committed;
            if (!grower_) {
                lim_ = base_ + usable();
            }
            return true;
        }
        TOPSTACK_SLOW_PATH AllocResult try_alloc_slow(std::size_t bytes, std::size_t align) {
            reclaim_top();
            std::size_t t = top();
            const auto address = reinterpret_cast<std::uintptr_t>(base_) + t;
            const auto fit = detail::allocation_fit(address, limit_ - t, bytes, align);
            if (!fit.fits) {
                return {nullptr, AllocError::OutOfReserve};
            }
            const auto start = t + fit.padding;
            const auto end = t + fit.consumed;
            if (end > usable() && !advance(end)) {
                return {nullptr, AllocError::CommitFailed};
            }
            set_top(end);
            return {base_ + start, AllocError::Ok};
        }
        struct GrowState {
            char* end;
            char* cap;
        };
        GrowState* grower_ = nullptr;
};
#if defined(_MSC_VER) && !defined(__clang__)
#  define TOPSTACK_NO_UNIQUE_ADDRESS [[msvc::no_unique_address]]
#else
#  define TOPSTACK_NO_UNIQUE_ADDRESS [[no_unique_address]]
#endif

namespace detail {
#ifndef TOPSTACK_NO_FAIL
struct Unwind {
    Unwind() {}                      // only `end` says whether it is linked; unwind_link sets the rest
    Unwind* prev;
    Unwind* next;
    void* owner;
    void (*end)(void*) = nullptr;
};

inline thread_local int catching = 0;
inline thread_local Unwind* unwind_top = nullptr;

inline void unwind_link(Unwind& u, void* owner, void(*end)(void*)) {
    u.owner = owner;
    u.end = end;
    u.prev = nullptr;
    u.next = unwind_top;
    if (unwind_top) {
        unwind_top->prev = &u;
    }
    unwind_top = &u;
}

inline void unwind_unlink(Unwind& u) {
    if (u.prev) {
        u.prev->next = u.next;
    } else {
        unwind_top = u.next;
    }
    if (u.next) {
        u.next->prev = u.prev;
    }
    u.end = nullptr;
}

template <class T>
inline void link_if_catching(Unwind& u, T* owner) {
    if (catching) [[unlikely]] {
        unwind_link(u, owner, [](void* p) { static_cast<T*>(p)->~T(); });
    }
}
inline void unlink_if_linked(Unwind& u) {
    if (u.end) [[unlikely]] {
        unwind_unlink(u);
    }
}
#else
struct Unwind {};
template <class T>
inline void link_if_catching(Unwind&, T*) {}
inline void unlink_if_linked(Unwind&) {}
#endif
}

// A Scope rewinds a stack to where it was when the Scope was made, when the Scope is
// destroyed: Scope a; for the thread's plain stack, Scope a(stack); for a Stack, and
// Scope a(cs); for any other stack type with scope_stack() and scope_enter(), such as a
// CompactStack. For those, the Scope marks the Stack that scope_stack() gives, and
// scope_enter() leaves a cleanup there that rewinds the other stack, so the Scope's own
// rewind of that Stack rewinds the other stack too.
//
// Scope is BasicScope<Stack>. BasicScope e(cs); (or auto e = cs.scope();) is a
// BasicScope<CompactStack>, which marks and rewinds cs itself: a faster Scope on a
// CompactStack, for a hot loop. Both are undone by fail()/catch_from in the same way.
template <class S = Stack>
class BasicScope;

template <>
class BasicScope<Stack> {
    private:
        Stack& stack_;
        Stack::Mark mark_;
        heap_hook::Mark heap_;
        TOPSTACK_NO_UNIQUE_ADDRESS detail::Unwind unwind_;
    public:
        explicit BasicScope(Stack& s) : stack_(s), mark_(s.mark()), heap_(heap_hook::enter()) {
            detail::link_if_catching(unwind_, this);
        }
        template <class S>
            requires(!std::is_same_v<S, Stack> && requires(S& s) {
                { s.scope_stack() } -> std::same_as<Stack&>;
                s.scope_enter();
            })
        explicit BasicScope(S& s) : BasicScope(s.scope_stack()) {
            s.scope_enter();
        }
        inline BasicScope();
        ~BasicScope() {
            detail::unlink_if_linked(unwind_);
            heap_hook::exit(heap_);
            stack_.rewind(mark_);
        }
        BasicScope(const BasicScope&) = delete;
        BasicScope& operator=(const BasicScope&) = delete;
};

using Scope = BasicScope<Stack>;

template <class S>
class BasicScope {
    static_assert(requires(S& s) { s.rewind(s.mark()); }, "BasicScope<S> needs S::mark() and S::rewind(Mark)");
    private:
        S& stack_;
        typename S::Mark mark_;
        heap_hook::Mark heap_;
        TOPSTACK_NO_UNIQUE_ADDRESS detail::Unwind unwind_;
    public:
        explicit BasicScope(S& s) : stack_(s), mark_(s.mark()), heap_(heap_hook::enter()) {
            detail::link_if_catching(unwind_, this);
        }
        ~BasicScope() {
            detail::unlink_if_linked(unwind_);
            heap_hook::exit(heap_);
            stack_.rewind(mark_);
        }
        BasicScope(const BasicScope&) = delete;
        BasicScope& operator=(const BasicScope&) = delete;
};

BasicScope() -> BasicScope<Stack>;
template <class S>
    requires requires(S& s) { s.rewind(s.mark()); }
BasicScope(S&) -> BasicScope<S>;

CreateResult Stack::create(std::size_t size, std::size_t step) {
    if (step == 0) {
        return {nullptr, CreateError::ZeroCommitStep};
    }
    const std::size_t page = os::page_size();
    if (size == 0) {
        return {nullptr, CreateError::ZeroSize};
    } else if (size > SIZE_MAX - page) {
        return {nullptr, CreateError::SizeTooLarge};
    }
    if (step > SIZE_MAX - page) {
        return {nullptr, CreateError::SizeTooLarge};
    }
    step = (step + page - 1) / page * page;
    size = (size + page - 1) / page * page;
    if (size > (std::size_t(2) << 30)) {
        return {nullptr, CreateError::SizeTooLarge};
    }
    static std::atomic<unsigned> stacks_made{0};
    unsigned n = stacks_made.fetch_add(1, std::memory_order_relaxed);
    // Starting each stack at a different offset spreads stacks over the cache's sets. The
    // offset is at most 1 MB, and at most a sixteenth of the stack's size.
    const std::size_t colors = std::min(relay::max_color, size / 16) / page;
    std::size_t color = colors ? ((n * 0x9E3779B1u) >> 24) % colors * page : 0;
    const auto regions = static_cast<std::uint32_t>((color + size + relay::region_size - 1) >> relay::region_bits);
    std::unique_ptr<Stack> stack(new Stack(nullptr, size, step));
    relay::Slice slice = relay::take_slice(regions, stack.get());
    if (!slice.block) {
        return {nullptr, CreateError::ReserveFailed};
    }
    char* data = reinterpret_cast<char*>(slice.block + (std::size_t(slice.first) << relay::region_bits) + color);
    stack->cur_ = stack->base_ = data;
    stack->first_region_ = slice.first;
    stack->regions_ = regions;
    return {std::move(stack), CreateError::Ok};
}

Stack::Stack(char* base, std::size_t reserved, std::size_t step)
    : cur_(base),
      lim_(nullptr),
      base_(base),
      committed_(0),
      limit_(reserved),
      commit_step_(step)
{

    assert(reserved > 0);
#if defined(TOPSTACK_PREFAULT) && defined(__linux__)
    if (os::small_pages()) {
        soft_ = os::prefault_from;
    }
#endif
}

Stack::~Stack() {
    if (!regions_) return;   // create failed before giving it any
    rewind({0, 0, this});
#if defined(TOPSTACK_PREFAULT) && defined(__linux__)
    if (pf_end_) {
        os::Prefaulter::drain_this_thread();
    }
#endif
    relay::give_slice(os::block_of(base_), first_region_, regions_);
}

inline AllocResult Stack::try_alloc(std::size_t bytes, std::size_t align) {
    if (!std::has_single_bit(align)) [[unlikely]] {
        return {nullptr, AllocError::InvalidAlignment};
    }
    if (align <= detail::fast_align_max && bytes <= detail::fast_bytes_max) [[likely]] {
        // cur_ is at most the end of the stack's block, and create() keeps that at least
        // fast_slack below the top of the address space, so neither sum wraps. While a
        // GrowBuf is growing, lim_ is null and every request goes to the slow path.
        const auto start = (reinterpret_cast<std::uintptr_t>(cur_) + (align - 1)) & ~(align - 1);
        const auto end = start + bytes;
        if (end <= reinterpret_cast<std::uintptr_t>(lim_)) [[likely]] {
            cur_ = reinterpret_cast<char*>(end);
            // start >= cur_ > 0: telling the compiler lets callers drop their null checks.
            #if defined(__GNUC__) || defined(__clang__)
            if (start == 0) __builtin_unreachable();
            #elif defined(_MSC_VER)
            __assume(start != 0);
            #endif
            return {reinterpret_cast<void*>(start), AllocError::Ok};
        }
    }
    return try_alloc_slow(bytes, align);
}
inline void* Stack::alloc(std::size_t bytes, std::size_t align) {
    return try_alloc(bytes, align).ptr;
}

void Stack::rewind_slow(const Mark& m) {
    if (m.owner != this || m.top_ > current_top() || m.notes > notes_.size()) [[unlikely]] {
        rule_violation("Stack::rewind: mark does not belong to this stack or is ahead of its current state");
    }
    if (grower_ && static_cast<std::size_t>(grower_->end - base_) > m.top_) {
        rule_violation("a rewind would free part of a GrowBuf that is still growing: the buffer "
                               "grew after this mark was taken (for example, it was created outside a "
                               "Scope and pushed to inside it). Create the buffer inside the Scope, or "
                               "give the Scope's allocations a different stack.");
    }
    // Read now: m may itself be in the memory this frees.
    const std::size_t to = m.top_;
    const std::size_t keep = m.notes;
    reclaim_top();
    std::size_t t = top();
    while (notes_.size() > keep) {
        Note n = notes_.back();
        notes_.pop_back();
        n.destroy(n.object);
    }
    #ifndef NDEBUG
        std::memset(base_ + to, 0xDD, t - to);
    #endif
    std::size_t offset = static_cast<std::size_t>(base_ - reinterpret_cast<char*>(os::block_of(base_)));
    relay::freed(os::block_of(base_), offset + to, offset + t);
    set_top(to);
}

} // end of topstack namespace

#include <topstack/stack_set.hpp>
