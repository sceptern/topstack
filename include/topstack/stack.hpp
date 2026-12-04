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
#include <utility>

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

namespace topstack {

namespace os {

inline std::size_t page_size() {
#if defined(_WIN32)
    SYSTEM_INFO si; GetSystemInfo(&si); return si.dwPageSize;
#else
    return static_cast<std::size_t>(sysconf(_SC_PAGESIZE));
#endif
}

// Every stack lives in its own block: block_size bytes of address space starting at
// a multiple of block_size. Any address inside a stack then finds the start of its
// block by masking off the low bits, which is how a Ref16 finds its relay tables.
// Only address space is reserved; memory is committed as parts get used.
inline constexpr std::size_t block_size = std::size_t(16) << 30;

inline std::uintptr_t block_of(const void* p) {
    return reinterpret_cast<std::uintptr_t>(p) & ~(block_size - 1);
}

inline void* reserve_block() {
#if defined(_WIN32)
    for (int attempt = 0; attempt < 16; ++attempt) {
        void* probe = VirtualAlloc(nullptr, 2 * block_size, MEM_RESERVE, PAGE_NOACCESS);
        if (!probe) return nullptr;
        std::uintptr_t a = (reinterpret_cast<std::uintptr_t>(probe) + block_size - 1) & ~(block_size - 1);
        VirtualFree(probe, 0, MEM_RELEASE);
        void* p = VirtualAlloc(reinterpret_cast<void*>(a), block_size, MEM_RESERVE, PAGE_NOACCESS);
        if (p) return p;
    }
    return nullptr;
#else
    void* p = mmap(nullptr, 2 * block_size, PROT_NONE,
                   MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    if (p == MAP_FAILED) return nullptr;
    std::uintptr_t start = reinterpret_cast<std::uintptr_t>(p);
    std::uintptr_t a = (start + block_size - 1) & ~(block_size - 1);
    if (a > start) munmap(p, a - start);
    std::uintptr_t end = start + 2 * block_size;
    if (end > a + block_size) munmap(reinterpret_cast<void*>(a + block_size), end - (a + block_size));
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

inline void release_block(void* p) {
#if defined(_WIN32)
    VirtualFree(p, 0, MEM_RELEASE);
#else
    munmap(p, block_size);
#endif
}

} // namespace os


namespace relay {
    inline constexpr std::size_t max_data    = std::size_t(2) << 30;
    inline constexpr unsigned    region_bits = 16;
    inline constexpr std::size_t max_color   = std::size_t(1) << 20;
    inline constexpr std::size_t span        = max_data + max_color;
    inline constexpr std::size_t regions     = span >> region_bits;
    inline constexpr std::size_t slots       = 32768;
    inline constexpr std::size_t dense_slots = 32;

    struct Entry {
        std::uint32_t target;
        std::uint16_t link_pos;
        std::uint16_t unused;
    };

    inline constexpr std::size_t counts_at = std::size_t(4) << 30;
    inline constexpr std::size_t owner_at  = counts_at - (std::size_t(64) << 10);
    inline constexpr std::size_t align64k(std::size_t n) { return (n + 0xFFFF) & ~std::size_t(0xFFFF); }
    inline constexpr std::size_t dense_at  = align64k(counts_at + regions * sizeof(std::uint32_t));
    inline constexpr std::size_t big_at    = align64k(dense_at + regions * dense_slots * sizeof(Entry));
    inline constexpr std::size_t big_bytes = slots * sizeof(Entry);
    static_assert(big_at + regions * big_bytes <= os::block_size);

    inline void*& owner(std::uintptr_t block) {
        return *reinterpret_cast<void**>(block + owner_at);
    }
    inline std::uint32_t* counts(std::uintptr_t block) {
        return reinterpret_cast<std::uint32_t*>(block + counts_at);
    }
    inline Entry& entry(std::uintptr_t block, std::size_t region, std::size_t i) {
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
        std::size_t first = (new_top + (std::size_t(1) << region_bits) - 1) >> region_bits;
        std::size_t last  = (old_top - 1) >> region_bits;
        std::uint32_t* c = counts(block);
        for (std::size_t r = first; r <= last; ++r) {
            c[r] = 0;
        }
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

enum class AllocError { Ok, OutOfReserve, CommitFailed };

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

template <class T, bool Nullable> class BasicLink8;

class Scope;
template <class T> class Escape;
namespace detail {

struct EscapeEntry {
    Scope* scope;
    char* at;
    std::size_t size, align;
    std::size_t final;
    void (*move)(void* to, void* from);
    void (*destroy)(void*);
};
inline thread_local std::size_t escape_count = 0;
inline std::vector<EscapeEntry>& escape_list() {
    static thread_local std::vector<EscapeEntry> list;
    return list;
}
inline thread_local Scope* innermost_scope = nullptr;

struct Relocation {
    std::uintptr_t lo, hi;
    const EscapeEntry* first;
    const EscapeEntry* last;
    char* base;
};
inline thread_local const Relocation* relocating = nullptr;

inline const void* relocate_target(const void* t) {
    const Relocation& r = *relocating;
    std::uintptr_t p = reinterpret_cast<std::uintptr_t>(t);
    if (!t || p < r.lo || p >= r.hi) {
        return t;
    }
    for (const EscapeEntry* e = r.first; e != r.last; ++e) {
        std::uintptr_t at = reinterpret_cast<std::uintptr_t>(e->at);
        if (p >= at && p - at < e->size) {
            return r.base + e->final + (p - at);
        }
    }
    rule_violation("an escaping link points at something its Scope frees: let its target "
                   "escape too, or link to something made before the Scope");
}

template <class T>
inline T* relocated(T* t) {
    if (relocating) [[unlikely]] {
        return static_cast<T*>(const_cast<void*>(relocate_target(t)));
    }
    return t;
}

} // namespace detail

class Stack {
    template <class T> friend class GrowBuf;
    template <class T, bool Nullable> friend class BasicLink8;
    friend class Scope;
    template <class T> friend class Escape;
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

        [[nodiscard]] AllocResult try_alloc(std::size_t bytes, std::size_t align=alignof(std::max_align_t));
        [[nodiscard]] void* alloc(std::size_t bytes, std::size_t align=alignof(std::max_align_t));

        std::size_t used() const { return current_top(); }
        std::size_t committed() const {return committed_;}
        std::size_t reserved() const {return limit_;};
        std::size_t commit_step() const { return commit_step_; }
         [[nodiscard]] Mark mark() const { return {current_top(), notes_.size(), this}; }
        std::size_t note_count() const { return notes_.size(); }
        const void* base() const { return base_; }
        bool growing() const { return grower_ != nullptr; }
        void add_cleanup(void* object, void (*destroy)(void*)) { notes_.push_back({object, destroy}); }
        inline void rewind(Mark m);
        bool free_top(void* p, std::size_t bytes) {
            char* start = static_cast<char*>(p);
            if (start + bytes != base_ + current_top() || start < base_) {
                return false;
            }
            rewind({static_cast<std::size_t>(start - base_), notes_.size(), this});
            return true;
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
            committed_ = new_committed;
            if (!grower_) {
                lim_ = base_ + usable();
            }
            return true;
        }
        TOPSTACK_SLOW_PATH AllocResult try_alloc_slow(std::size_t bytes, std::size_t align) {
            reclaim_top();
            std::size_t t = top();
            std::uintptr_t addr = reinterpret_cast<std::uintptr_t>(base_) + t;
            std::uintptr_t aligned = (addr + align - 1) / align * align;
            std::size_t padding = aligned - addr;
            if (padding > limit_ - t) {
                return {nullptr, AllocError::OutOfReserve};
            }
            std::size_t start = t + padding;
            if (bytes > limit_ - start) {
                return {nullptr, AllocError::OutOfReserve};
            }
            std::size_t end = start + bytes;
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
    Unwind* prev = nullptr;
    Unwind* next = nullptr;
    void* owner = nullptr;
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

class Scope {
    private:
        Stack& stack_;
        Stack::Mark mark_;
        Scope* outer_;
        std::size_t escapes_at_;
        std::size_t escapes_end_;
        TOPSTACK_NO_UNIQUE_ADDRESS detail::Unwind unwind_;
        template <class T> friend class Escape;

        TOPSTACK_SLOW_PATH void end_with_escapes() {
            std::vector<detail::EscapeEntry>& list = detail::escape_list();
            std::vector<detail::EscapeEntry> mine;
            std::size_t keep = escapes_at_;
            for (std::size_t i = escapes_at_; i < list.size(); ++i) {
                if (list[i].scope == this) {
                    mine.push_back(list[i]);
                } else {
                    list[keep++] = list[i];
                }
            }
            list.resize(keep);
            detail::escape_count = keep;
            if (mine.empty()) {
                stack_.rewind(mark_);
                return;
            }
            Stack& s = stack_;
            if (s.grower_ && static_cast<std::size_t>(s.grower_->end - s.base_) > mark_.top_) {
                rule_violation("a Scope would free part of a GrowBuf that is still growing: the buffer "
                            "grew after the Scope began. Create the buffer inside the Scope, or give "
                            "the Scope's allocations a different stack.");

            }
            s.reclaim_top();
            while (s.notes_.size() > mark_.notes) {
                Note n = s.notes_.back();
                s.notes_.pop_back();
                n.destroy(n.object);
            }

            char* base = s.base_;
            detail::Relocation r{reinterpret_cast<std::uintptr_t>(base + mark_.top_), reinterpret_cast<std::uintptr_t>(s.cur_), mine.data(), mine.data() + mine.size(), base};
            for (const detail::EscapeEntry& e : mine) {
                char* to = base + e.final;
                if (!e.move) {
                    if (to != e.at) {
                        std::memmove(to, e.at, e.size);
                    }
                    continue;
                }
                if (to + e.size <= e.at) {
                    detail::relocating = &r;
                    e.move(to, e.at);
                    detail::relocating = nullptr;
                } else {
                    void* spare = s.alloc(e.size, e.align);
                    if (!spare) {
                        rule_violation("out of memory while moving an Escape's value");
                    }
                    detail::relocating = &r;
                    e.move(spare, e.at);
                    detail::relocating = nullptr;
                    e.move(to, spare);
                }
            }
            const detail::EscapeEntry& last = mine.back();
            s.rewind({last.final + last.size, mark_.notes, &s});
            for (const detail::EscapeEntry& e : mine) {
                if (e.destroy) {
                    s.add_cleanup(base + e.final, e.destroy);
                }
            }
        }

    public:
        explicit Scope(Stack& s)
            : stack_(s), mark_(s.mark()), outer_(detail::innermost_scope),
                escapes_at_(detail::escape_count), escapes_end_(mark_.top_) {
            detail::innermost_scope = this;
            detail::link_if_catching(unwind_, this);
        }
        inline Scope();
        ~Scope() {
            detail::unlink_if_linked(unwind_);
            detail::innermost_scope = outer_;
            if (detail::escape_count != escapes_at_) [[unlikely]] {
                end_with_escapes();
            } else {
                stack_.rewind(mark_);
            }
        }
        Scope(const Scope&) = delete;
        Scope& operator=(const Scope&) = delete;
};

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
    char* base_address = static_cast<char*>(os::reserve_block());
    if (!base_address) {
        return {nullptr, CreateError::ReserveFailed};
    }
    if (!os::commit(base_address + relay::owner_at, relay::big_at - relay::owner_at)) {
        os::release_block(base_address);
        return {nullptr, CreateError::ReserveFailed};
    }
    os::advise_huge(base_address, os::block_size, false);
    static std::atomic<unsigned> stacks_made{0};
    unsigned n = stacks_made.fetch_add(1, std::memory_order_relaxed);
    std::size_t color = ((n * 0x9E3779B1u) >> 24) % (relay::max_color / page) * page;
    char* data = base_address + color;
#ifndef TOPSTACK_NO_HUGE_PAGES
    if (size > os::huge_from) {
        os::advise_huge(data + os::huge_from, size - os::huge_from, true);
    }
#endif
    std::unique_ptr<Stack> stack(new Stack(data, size, step));
    relay::owner(reinterpret_cast<std::uintptr_t>(base_address)) = stack.get();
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

    assert(base_ != nullptr);
    assert(reserved > 0);
#if defined(TOPSTACK_PREFAULT) && defined(__linux__)
    if (os::small_pages()) {
        soft_ = os::prefault_from;
    }
#endif
}

Stack::~Stack() {
    rewind({0, 0, this});
#if defined(TOPSTACK_PREFAULT) && defined(__linux__)
    if (pf_end_) {
        os::Prefaulter::drain_this_thread();
    }
#endif
    os::release_block(reinterpret_cast<void*>(os::block_of(base_)));
}

inline AllocResult Stack::try_alloc(std::size_t bytes, std::size_t align) {
    assert(std::has_single_bit(align));
    if (bytes <= (std::size_t(1) << 32)) {
        std::uintptr_t start = (reinterpret_cast<std::uintptr_t>(cur_) + align - 1) & ~(align - 1);
        std::uintptr_t end = start + bytes;
        if (end <= reinterpret_cast<std::uintptr_t>(lim_)) [[likely]] {
            cur_ = reinterpret_cast<char*>(end);
            #if defined(__GNUC__) || defined(__clang__)
            if (start == 0) __builtin_unreachable();
            #elif defined(_MSC_VER)
            __assume(start != 0);
            #endif
            return {reinterpret_cast<char*>(start), AllocError::Ok};
        }
    }

    return try_alloc_slow(bytes, align);
}
inline void* Stack::alloc(std::size_t bytes, std::size_t align) {
    return try_alloc(bytes, align).ptr;
}

void Stack::rewind(Mark m) {
    assert(m.owner == this);
    if (grower_ && static_cast<std::size_t>(grower_->end - base_) > m.top_) {
        rule_violation("a rewind would free part of a GrowBuf that is still growing: the buffer "
                               "grew after this mark was taken (for example, it was created outside a "
                               "Scope and pushed to inside it). Create the buffer inside the Scope, or "
                               "give the Scope's allocations a different stack.");
    }
    reclaim_top();
    std::size_t t = top();
    assert(m.top_ <= t);
    assert(m.notes <= notes_.size());
    while (notes_.size() > m.notes) {
        Note n = notes_.back();
        notes_.pop_back();
        n.destroy(n.object);
    }
    #ifndef NDEBUG
        std::memset(base_ + m.top_, 0xDD, t - m.top_);
    #endif
    std::size_t color = static_cast<std::size_t>(base_ - reinterpret_cast<char*>(os::block_of(base_)));
    relay::freed(os::block_of(base_), color + m.top_, color + t);
    set_top(m.top_);
}

} // end of topstack namespace

#include <topstack/stack_set.hpp>
