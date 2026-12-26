// heap_pool.hpp: HeapPool, a pool per type for heap objects, tied to topstack::Scope.
//
//   Account* a = topstack::heap_new<Account>(100, 500);  // this thread's Account pool
//   topstack::heap_delete(a);                           // checks the page's tag first
//
//   {
//     topstack::Scope s;
//     Node* tmp = topstack::heap_new<Node>(1);  // owned by s: destroyed at the brace
//     topstack::Escape<Node> keep(2);           // owned by the Scope outside s
//     keep->next = tmp->next;                   // used like a pointer
//   }                                           // (with no Scope outside, by nobody:
//                                               //  heap_delete it yourself)
//   topstack::heap_trim();   // give back this thread's empty memory now
//
// Memory comes in 32 MB segments placed wherever the system puts them. A pool
// takes runs of 4 KB pages from them: a small run first, growing to 64 KB.
// Each page is tagged, in its segment's header, with the pool that owns it for
// good, so memory only ever holds one type, even after it is given back and
// reused. A two-level map says which ranges are segments, and each thread
// caches the last two it looked up.
//
// Inside a Scope, heap_new takes the next slot of T's Scope stack. The first
// heap_new of T in a Scope marks where that stack was, and the Scope rewinds
// it to the mark at its closing brace, running destructors first.
#pragma once
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <new>
#include <type_traits>
#include <utility>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
#include <topstack/heap_hook.hpp>

#define TOPSTACK_HEAP_INLINE inline __attribute__((always_inline))
#define TOPSTACK_HEAP_LIKELY(x) __builtin_expect(!!(x), 1)
#define TOPSTACK_HEAP_UNLIKELY(x) __builtin_expect(!!(x), 0)

namespace topstack {
namespace detail {

using u8 = std::uint8_t;
using u32 = std::uint32_t;
using u64 = std::uint64_t;
using uptr = std::uintptr_t;
namespace hk = topstack::heap_hook;

constexpr unsigned kPageShift = 12;   // runs are made of 4 KB pages
constexpr std::size_t kPage = std::size_t(1) << kPageShift;
constexpr unsigned kBlockShift = 16;  // a full run is 64 KB (16 pages)
constexpr std::size_t kBlock = std::size_t(1) << kBlockShift;
constexpr u32 kRunMaxPages = u32(kBlock / kPage);
constexpr unsigned kSegShift = 25;    // segments of 32 MB
constexpr std::size_t kSeg = std::size_t(1) << kSegShift;
constexpr std::size_t kSegPages = kSeg >> kPageShift;
constexpr std::size_t kMaxSlot = 32768;
constexpr std::size_t kMaxPools = std::size_t(1) << 22;
constexpr std::size_t kPoolChunk = 4096;   // pools are made in chunks of this many
constexpr u32 kEmptyMs = 50;               // a spare run unused this long has its memory given back
constexpr std::size_t kCommitStep = std::size_t(2) << 20;

struct BlockInfo;

struct alignas(64) Pool {
    void* free = nullptr;     // this thread's free slots, links masked by address
    char* bump = nullptr;     // next never-used slot in the current run
    char* end = nullptr;
    void* owner = nullptr;    // owning thread's token (every Scope pool: g_scope_sentinel)
    u32 slot = 0;             // bytes per slot
    u32 frees = 0;            // frees since the last trim (Scope pool: slots held dead)
    u32 trim_at = 0;          // trim when frees reaches this
    u32 recip = 0;            // ceil(2^32 / slot), to check slot boundaries
    u32 index = 0;
    u32 per_block = 0;        // slots in a full 64 KB run
    u32 next_pages = 1;       // pages in the next new run (grows to 16)
    u32 nblocks = 0, nspare = 0;
    u32 cap = 0;              // slots in runs in use
    u32 scope_epoch = 0;      // last Scope that recorded this pool (to sweep, or its mark)
    u32 live = 0;             // objects handed out and not freed on this thread
    u32 has_dtor = 0;         // Scope pool: its objects have destructors, so each has an owned entry
    BlockInfo* cur = nullptr;    // run being carved by bump (Scope pool: top of the stack)
    BlockInfo* blocks = nullptr; // all of this pool's runs
    BlockInfo* spare = nullptr;  // emptied runs waiting for reuse
    const void* vptr = nullptr;  // first object's vtable, for classes with one
    const void* key = nullptr;   // the type this pool holds
    std::atomic<void*> remote{nullptr};  // slots freed by other threads
    void* scope_thread = nullptr;        // Scope pool: the thread whose stack it is
    char* floor = nullptr;               // Scope pool: deletes free slots down to here at most
    char* high = nullptr;                // Scope pool: how far bump had come in this run before deletes
                                         // moved it back; an inner Scope starts above it
    char** dead = nullptr;               // Scope pool: deleted slots found by scope_sweep, not yet used
                                         // again. The innermost marked Scope's: dead_from to dead_n
    std::size_t dead_n = 0, dead_from = 0, dead_cap = 0;
    u32 sweep_at = 0;                    // Scope pool: the innermost marked Scope sweeps when frees reaches this
    u32 mark = 0;                        // Scope pool: its newest entry in t_touched, plus 1
    u32 mark_depth = 0;                  // Scope pool: the depth of the Scope that made it
};

struct BlockInfo {
    BlockInfo* next;
    BlockInfo* spare_next;  // in the pool's spare list
    char* base;
    u32 slots;              // slots in this run
    u32 pages;
    u32 count;              // scratch for trimming
    u32 released;           // 0 in use, 1 memory given back, 2 spare but still resident
    u32 empty_since;
    u32 pad;
};

// A segment's first pages describe the rest. Each 4 KB page has a tag:
// (pool index + 1) << 4 | the page's place in its run.
struct Segment {
    u64 magic;
    u32 tags[kSegPages];
    BlockInfo infos[kSegPages];   // used at the first page of each run
    u64 live[kSeg / 16 / 64];     // Escape objects alive: 1 bit per 16 bytes
    u64 dead[kSeg / 16 / 64];     // Scope-owned objects destroyed, slot not yet free
};
constexpr std::size_t kSegHeader = (sizeof(Segment) + kBlock - 1) & ~(kBlock - 1);
constexpr u64 kSegMagic = 0x48656170506f6f6cull;

// ---- Shared state ----
inline std::atomic<u8*> g_seg_map[std::size_t(1) << (47 - 36)];   // which 32 MB ranges are segments
inline thread_local uptr t_seg0 = 1, t_seg1 = 1;                  // this thread's last two segments
inline Pool* g_pool_chunks[kMaxPools / kPoolChunk];
inline std::mutex g_lock;                 // segments, new runs and pool chunks
inline std::atomic<u32> g_next_pool{0};
inline std::atomic<u64> g_resident_pages{0};
inline char* g_bump = nullptr;            // next unused 64 KB in the current segment
inline char* g_seg_end = nullptr;
inline char* g_committed = nullptr;       // end of the part made writable so far
inline thread_local char* t_carve[4];     // small runs are cut from a 64 KB run per thread and size
inline thread_local u32 t_carve_left[4];
inline thread_local char t_token = 0;     // its address names the thread
inline char g_scope_sentinel = 0;         // owner of every Scope pool

// heap_new objects with destructors, and Escape objects, that open Scopes own,
// oldest first; hk::owned counts them.
struct Owned { void* obj; void (*dtor)(void*); Pool* pool; std::size_t depth; };
inline thread_local Owned* t_own = nullptr;
inline thread_local std::size_t t_own_cap = 0;
inline thread_local bool t_leaving = false;   // a Scope is destroying what it owns
// Pools that had frees while Scopes were open, and Scope pools with the mark
// each Scope left on them, innermost last; hk::touched counts them.
// dead_from is where the deleted slots of the Scope outside that mark begin.
struct Touch {
    Pool* p; BlockInfo* run; char* bump; char* prev_floor; char* high;
    std::size_t dead_from; u32 prev_mark; u32 prev_depth; u32 sweep_at;
};
inline thread_local Touch* t_touched = nullptr;
inline thread_local std::size_t t_touched_cap = 0;

void* refill(Pool* p);
Pool* new_pool(std::size_t slot, std::size_t align, const void* key);
[[noreturn]] void fatal(const char* what);
[[noreturn]] void double_delete();
void free_in_scope(Pool* p, void* q);
void free_slow(Pool* p, void* q);
void maybe_trim(Pool* p);
void grow_owned();
void* scope_alloc_slow(Pool* p);
void* scope_refill(Pool* p);
Pool* make_scope_pool(std::size_t slot, std::size_t align, const void* key);
bool pre_delete_slow(Pool* p, void* q);
void scope_pop_more(Pool* p);
std::size_t trim(Pool* p, bool now, bool keep);
std::size_t give_back_spares(Pool* p, bool all);
void set_trim_at(Pool* p);

// Finding a pointer's segment, pool and run
TOPSTACK_HEAP_INLINE void* thread_token() { return &t_token; }
TOPSTACK_HEAP_INLINE Pool* pool_at(u32 i) { return g_pool_chunks[i / kPoolChunk] + (i % kPoolChunk); }
TOPSTACK_HEAP_INLINE uptr seg_base(const void* q) { return reinterpret_cast<uptr>(q) & ~(kSeg - 1); }

__attribute__((noinline)) inline Segment* seg_of_slow(uptr base) {
    if (base == t_seg1) { t_seg1 = t_seg0; t_seg0 = base; return reinterpret_cast<Segment*>(base); }
    if (base >> 47) return nullptr;
    u8* m = g_seg_map[base >> 36].load(std::memory_order_acquire);
    if (!m || !m[(base >> kSegShift) & ((1u << (36 - kSegShift)) - 1)]) return nullptr;
    t_seg1 = t_seg0;
    t_seg0 = base;
    return reinterpret_cast<Segment*>(base);
}
// The segment that holds q, or null if q is not HeapPool memory.
TOPSTACK_HEAP_INLINE Segment* seg_of(const void* q) {
    const uptr base = seg_base(q);
    if (TOPSTACK_HEAP_LIKELY(base == t_seg0)) return reinterpret_cast<Segment*>(base);
    return seg_of_slow(base);
}
TOPSTACK_HEAP_INLINE u32 tag_in(const Segment* s, const void* q) {
    return s->tags[(reinterpret_cast<uptr>(q) - reinterpret_cast<uptr>(s)) >> kPageShift];
}
// q's offset in its run, from its page tag.
TOPSTACK_HEAP_INLINE u64 run_offset(const void* q, u32 tag) {
    return (reinterpret_cast<uptr>(q) & (kPage - 1)) + (u64(tag & 15) << kPageShift);
}
TOPSTACK_HEAP_INLINE BlockInfo* info_of(const void* q) {
    Segment* s = reinterpret_cast<Segment*>(seg_base(q));
    const std::size_t page = (reinterpret_cast<uptr>(q) - reinterpret_cast<uptr>(s)) >> kPageShift;
    return &s->infos[page - (s->tags[page] & 15)];
}
// Pool of the run that holds q, or null if q is not HeapPool memory.
TOPSTACK_HEAP_INLINE Pool* pool_of(void* q) {
    const Segment* s = seg_of(q);
    if (!s) return nullptr;
    const u32 tag = tag_in(s, q);
    if (TOPSTACK_HEAP_UNLIKELY(!tag)) fatal("delete of a pointer that HeapPool did not hand out");
    return pool_at((tag >> 4) - 1);
}

// Ordinary pools: a free list, then never-used slots, then a new run
// Free-list links are XORed with their own address, so a stray write is less useful.
TOPSTACK_HEAP_INLINE void* link(void* next, void* at) {
    return reinterpret_cast<void*>(reinterpret_cast<uptr>(next) ^ (reinterpret_cast<uptr>(at) >> 12));
}
TOPSTACK_HEAP_INLINE void* pool_alloc(Pool* p) {
    ++p->live;
    if (void* q = p->free) {
        p->free = link(*static_cast<void**>(q), q);
        return q;
    }
    if (p->bump != p->end) {
        void* q = p->bump;
        p->bump += p->slot;
        return q;
    }
    return refill(p);
}
// Checks that an offset in a run is the start of a slot: one multiply, no divide.
TOPSTACK_HEAP_INLINE void check_offset(const Pool* p, u64 off) {
    if (TOPSTACK_HEAP_UNLIKELY(((off * p->recip) >> 32) * p->slot != off)) fatal("delete of a pointer into the middle of an object");
}
TOPSTACK_HEAP_INLINE void check_slot(const Pool* p, void* q) {
    const Segment* s = seg_of(q);
    if (TOPSTACK_HEAP_UNLIKELY(!s)) fatal("delete of a pointer that HeapPool did not hand out");
    const u32 tag = tag_in(s, q);
    if (TOPSTACK_HEAP_UNLIKELY((tag >> 4) != p->index + 1)) fatal("delete of an object through the wrong pool (wrong type?)");
    check_offset(p, run_offset(q, tag));
}
TOPSTACK_HEAP_INLINE void pool_free(Pool* p, void* q) {
    if (TOPSTACK_HEAP_UNLIKELY(p->owner != thread_token())) { free_slow(p, q); return; }
    if (TOPSTACK_HEAP_UNLIKELY(hk::depth != 0)) { free_in_scope(p, q); return; }
    --p->live;
    *static_cast<void**>(q) = link(p->free, q);
    p->free = q;
    if (TOPSTACK_HEAP_UNLIKELY(++p->frees >= p->trim_at)) maybe_trim(p);
}

// Each type's two pools on each thread
template <class T> struct TypeKey { static constexpr char id = 0; };
template <class T> TOPSTACK_HEAP_INLINE const void* type_key() { return &TypeKey<std::remove_cv_t<T>>::id; }

template <class T> struct TypePool { static inline thread_local Pool* p = nullptr; };   // outside Scopes, and Escape
template <class T> struct ScopePool { static inline thread_local Pool* p = nullptr; };  // the Scope stack
template <class T> __attribute__((noinline)) Pool* make_type_pool() {
    return TypePool<T>::p = new_pool(sizeof(T), alignof(T), type_key<T>());
}
template <class T> TOPSTACK_HEAP_INLINE Pool* type_pool() {
    Pool* p = TypePool<T>::p;
    return TOPSTACK_HEAP_LIKELY(p != nullptr) ? p : make_type_pool<T>();
}

template <class T> __attribute__((noinline)) Pool* owning_pool_slow(void* q) {
    Pool* p = pool_of(q);
    if (!p) fatal("delete of a pointer that HeapPool did not hand out");
    if (p->key != type_key<T>()) fatal("delete of an object through the wrong type's pool");
    check_slot(p, q);
    return p;
}
// The pool that owns q, checked to hold T's and q to be the start of a slot.
// Fast case: q is in the segment this thread used last, in one of its pools for T.
template <class T> TOPSTACK_HEAP_INLINE Pool* owning_pool(void* q) {
    const uptr base = seg_base(q);
    if (TOPSTACK_HEAP_LIKELY(base == t_seg0)) {
        const u32 tag = tag_in(reinterpret_cast<const Segment*>(base), q);
        Pool* mine = TypePool<T>::p;
        if (TOPSTACK_HEAP_LIKELY(mine && (tag >> 4) == mine->index + 1)) {
            check_offset(mine, run_offset(q, tag));
            return mine;
        }
        mine = ScopePool<T>::p;
        if (TOPSTACK_HEAP_LIKELY(mine && (tag >> 4) == mine->index + 1)) {
            check_offset(mine, run_offset(q, tag));
            return mine;
        }
    }
    return owning_pool_slow<T>(q);
}

template <class T> TOPSTACK_HEAP_INLINE void check_vtable(Pool* p, const T* obj) {
    if constexpr (std::is_polymorphic_v<T>) {
        const void* v = *reinterpret_cast<const void* const*>(obj);
        if (TOPSTACK_HEAP_UNLIKELY(p->vptr != v)) {
            if (!p->vptr) p->vptr = v;
            else fatal("an object's vtable does not match its pool's type (type confusion or corruption)");
        }
    }
}

// Live and dead bits: one bit per 16 bytes
// live: an Escape object exists. dead: a Scope object was deleted or
// destroyed and its slot isn't free yet, so a second delete is caught.
template <bool Dead = false> TOPSTACK_HEAP_INLINE u64* live_word(const void* q, u64& bit) {
    Segment* s = reinterpret_cast<Segment*>(seg_base(q));
    const u64 i = (reinterpret_cast<uptr>(q) - reinterpret_cast<uptr>(s)) >> 4;
    bit = u64(1) << (i & 63);
    return Dead ? &s->dead[i >> 6] : &s->live[i >> 6];
}
TOPSTACK_HEAP_INLINE bool live_test(const void* q) { u64 b; const u64* w = live_word(q, b); return (*w & b) != 0; }
TOPSTACK_HEAP_INLINE void live_set(const void* q) { u64 b; u64* w = live_word(q, b); *w |= b; }
TOPSTACK_HEAP_INLINE void live_clear(const void* q) { u64 b; u64* w = live_word(q, b); *w &= ~b; }
TOPSTACK_HEAP_INLINE bool dead_test(const void* q) { u64 b; const u64* w = live_word<true>(q, b); return (*w & b) != 0; }
TOPSTACK_HEAP_INLINE void dead_set(const void* q) { u64 b; u64* w = live_word<true>(q, b); *w |= b; }
TOPSTACK_HEAP_INLINE void dead_clear(const void* q) { u64 b; u64* w = live_word<true>(q, b); *w &= ~b; }
// A Scope pool slot whose object is deleted, held until its Scope ends.
TOPSTACK_HEAP_INLINE void scope_hold(Pool* p, void* q) { dead_set(q); ++p->frees; }

// ---- Ownership by Scopes ----
TOPSTACK_HEAP_INLINE void note_owned(Pool* p, void* obj, void (*dtor)(void*), std::size_t depth) {
    const std::size_t n = hk::owned;
    if (TOPSTACK_HEAP_UNLIKELY(n == t_own_cap)) grow_owned();
    t_own[n] = Owned{obj, dtor, p, depth};
    hk::owned = n + 1;
}
// An Escape object owned by an outer Scope: its live bit is set until it is destroyed.
TOPSTACK_HEAP_INLINE void own(Pool* p, void* obj, void (*dtor)(void*), std::size_t depth) {
    note_owned(p, obj, dtor, depth);
    live_set(obj);
}
// True when q was destroyed by the Scope that is ending now (a destructor
// deleting an object its Scope already destroyed): skip it. Fatal for any
// other second delete of an object a Scope owns.
TOPSTACK_HEAP_INLINE bool scope_dead(void* q) {
    if (live_test(q) || !dead_test(q)) return false;
    if (t_leaving) return true;
    double_delete();
}
template <class T> TOPSTACK_HEAP_INLINE void (*dtor_of())(void*) {
    if constexpr (std::is_trivially_destructible_v<T>) return nullptr;
    else return [](void* x) { static_cast<T*>(x)->~T(); };
}

// From T's ordinary pool. With depth, the Scope at that depth owns it.
template <class T, class... A> TOPSTACK_HEAP_INLINE T* make_owned(std::size_t depth, A&&... args) {
    static_assert(sizeof(T) <= kMaxSlot, "heap_new: type too large for a HeapPool slot");
    Pool* p = type_pool<T>();
    void* q = pool_alloc(p);
    T* obj;
    if constexpr (std::is_nothrow_constructible_v<T, A&&...>) {
        obj = ::new (q) T(std::forward<A>(args)...);
    } else {
        try {
            obj = ::new (q) T(std::forward<A>(args)...);
        } catch (...) {
            --p->live;
            *static_cast<void**>(q) = link(p->free, q);
            p->free = q;
            throw;
        }
    }
    check_vtable(p, obj);
    if (depth) own(p, q, dtor_of<T>(), depth);
    return obj;
}

// Scope pools: a stack per type and thread
template <class T> __attribute__((noinline)) Pool* make_scope_pool_for() {
    Pool* p = make_scope_pool(sizeof(T), alignof(T), type_key<T>());
    p->has_dtor = !std::is_trivially_destructible_v<T>;
    return ScopePool<T>::p = p;
}
// Next slot on p's stack. The slow path marks where the innermost Scope
// started, and uses deleted slots again.
TOPSTACK_HEAP_INLINE void* scope_alloc(Pool* p) {
    if (TOPSTACK_HEAP_UNLIKELY(p->scope_epoch != hk::epoch)) return scope_alloc_slow(p);
    char* q = p->bump;
    if (TOPSTACK_HEAP_LIKELY(q != p->end)) { p->bump = q + p->slot; return q; }
    return scope_refill(p);
}
template <class T, class... A> TOPSTACK_HEAP_INLINE T* make_scoped(A&&... args) {
    static_assert(sizeof(T) <= kMaxSlot, "heap_new: type too large for a HeapPool slot");
    Pool* p = ScopePool<T>::p;
    if (TOPSTACK_HEAP_UNLIKELY(!p)) p = make_scope_pool_for<T>();
    void* q = scope_alloc(p);
    T* obj;
    if constexpr (std::is_nothrow_constructible_v<T, A&&...>) {
        obj = ::new (q) T(std::forward<A>(args)...);
    } else {
        try {
            obj = ::new (q) T(std::forward<A>(args)...);
        } catch (...) {
            if (static_cast<char*>(q) + p->slot == p->bump) { if (p->bump > p->high) p->high = p->bump; p->bump = static_cast<char*>(q); }
            else scope_hold(p, q);   // the constructor made more of these: hold the slot
            throw;
        }
    }
    check_vtable(p, obj);
    if constexpr (!std::is_trivially_destructible_v<T>) note_owned(p, q, dtor_of<T>(), hk::depth);
    return obj;
}

} // namespace detail

// public API

// Inside a topstack::Scope, the object comes from T's Scope stack and the
// innermost Scope destroys it at its closing brace, if nothing deleted it
// first. Outside any Scope it lives until heap_delete.
template <class T, class... A> TOPSTACK_HEAP_INLINE T* heap_new(A&&... args) {
    if (detail::hk::depth) return detail::make_scoped<T>(std::forward<A>(args)...);
    return detail::make_owned<T>(0, std::forward<A>(args)...);
}

template <class T> TOPSTACK_HEAP_INLINE void heap_delete(T* obj) {
    namespace d = detail;
    if (!obj) return;
    if constexpr (std::is_polymorphic_v<T>) {
        // Delete through a base pointer: find the real pool from the page tag
        // and check the object's vtable against it.
        void* q = dynamic_cast<void*>(obj);
        d::Pool* p = d::pool_of(q);
        if (!p) d::fatal("heap_delete of a pointer that HeapPool did not hand out");
        d::check_slot(p, q);
        if (p->vptr && *reinterpret_cast<const void* const*>(q) != p->vptr) d::fatal("an object's vtable does not match its pool's type (type confusion or corruption)");
        if (TOPSTACK_HEAP_UNLIKELY(p->owner != d::thread_token())) { if (d::pre_delete_slow(p, q)) return; }
        else if (TOPSTACK_HEAP_UNLIKELY(d::hk::depth != 0) && d::scope_dead(q)) return;
        if constexpr (!std::is_trivially_destructible_v<T>) obj->~T();
        d::pool_free(p, q);
    } else {
        d::Pool* p = d::owning_pool<T>(obj);
        if constexpr (std::is_trivially_destructible_v<T>) {
            // The newest object on this thread's Scope stack: its slot is
            // reused now, like popping a stack.
            char* c = reinterpret_cast<char*>(obj);
            if (p->owner == &d::g_scope_sentinel && c + p->slot == p->bump && p->scope_thread == d::thread_token()
                && !d::t_leaving) {
                char* lim = p->cur->base;
                if (p->floor > lim && p->floor <= p->bump) lim = p->floor;
                if (TOPSTACK_HEAP_LIKELY(c >= lim)) {
                    if (p->bump > p->high) p->high = p->bump;
                    p->bump = c;
                    if (c > lim) d::scope_pop_more(p);
                    return;
                }
            }
        }
        if (TOPSTACK_HEAP_UNLIKELY(p->owner != d::thread_token())) { if (d::pre_delete_slow(p, obj)) return; }
        else if (TOPSTACK_HEAP_UNLIKELY(d::hk::depth != 0) && d::scope_dead(obj)) return;
        // A destructor that does nothing isn't called: the compiler could then
        // drop the object's last values, and a pointer kept too long must
        // still find a proper T here.
        if constexpr (!std::is_trivially_destructible_v<T>) obj->~T();
        d::pool_free(p, obj);
    }
}

// `delete p` is legal on a pointer to const; so is heap_delete. The object goes back to
// the pool of its unqualified type, the one heap_new took it from.
template <class T> TOPSTACK_HEAP_INLINE void heap_delete(const T* obj) { heap_delete(const_cast<T*>(obj)); }
template <class T> TOPSTACK_HEAP_INLINE void heap_delete(volatile T* obj) { heap_delete(const_cast<T*>(obj)); }
template <class T> TOPSTACK_HEAP_INLINE void heap_delete(const volatile T* obj) { heap_delete(const_cast<T*>(obj)); }

template <class T> class Escape;
namespace detail {
template <class X> struct IsEscape : std::false_type {};
template <class U> struct IsEscape<Escape<U>> : std::true_type {};
}

// An object that outlives the innermost Scope: Escape<T> e(args...) makes a T
// owned by the Scope outside the innermost one (with no Scope outside, by
// nobody: heap_delete it yourself). It is used like a pointer and holds only
// one. Its type says the object may outlive the Scope it was made in, so a
// checker can allow an Escape<T> to leave a Scope and refuse a heap_new
// pointer that does. There is no way to turn a heap_new pointer into one:
// the Scope's stack is rewound at its brace, and the object with it.
template <class T> class Escape {
public:
    template <class... A>
        requires(!(sizeof...(A) == 1 && (detail::IsEscape<std::remove_cvref_t<A>>::value && ...)))
    explicit Escape(A&&... args) {
        const std::size_t d = detail::hk::depth;
        p_ = detail::make_owned<T>(d ? d - 1 : 0, std::forward<A>(args)...);
    }
    Escape(const Escape&) = default;
    Escape& operator=(const Escape&) = default;
    // Escape<Derived> to Escape<Base>.
    template <class U> requires(!std::is_same_v<U, T> && std::is_convertible_v<U*, T*>)
    Escape(const Escape<U>& o) : p_(o.get()) {}

    T* get() const { return p_; }
    T* operator->() const { return p_; }
    T& operator*() const { return *p_; }
    operator T*() const { return p_; }

private:
    T* p_;
};
template <class T> TOPSTACK_HEAP_INLINE void heap_delete(const Escape<T>& e) { heap_delete(e.get()); }

inline std::size_t scope_owned() { return detail::hk::owned; }
std::size_t heap_trim();
std::size_t heap_resident_bytes();

// ---- The slow paths ----
namespace detail {

[[noreturn]] inline void fatal(const char* what) {
    char buf[200];
    int n = std::snprintf(buf, sizeof buf, "HeapPool: %s\n", what);
    if (::write(2, buf, std::size_t(n)) < 0) {}
    std::abort();
}
[[noreturn]] inline void double_delete() { fatal("delete of an object that its Scope already destroyed, or that was already deleted"); }

inline void* map_or_die(std::size_t bytes, int prot) {
    // Reserved, not committed: pages only count once written.
    void* m = ::mmap(nullptr, bytes, prot, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    if (m == MAP_FAILED) fatal("out of address space");
    return m;
}
inline void make_writable(void* at, std::size_t bytes) {
    if (::mprotect(at, bytes, PROT_READ | PROT_WRITE) != 0) fatal("out of memory");
}

// A new 32 MB segment at an address aligned to its size, wherever the system
// has room. Only its header is made writable now; the rest as runs are cut.
inline void new_segment_locked() {
    char* raw = static_cast<char*>(map_or_die(2 * kSeg, PROT_NONE));
    char* base = reinterpret_cast<char*>((reinterpret_cast<uptr>(raw) + kSeg - 1) & ~(kSeg - 1));
    if (base > raw) ::munmap(raw, std::size_t(base - raw));
    if (base + kSeg < raw + 2 * kSeg) ::munmap(base + kSeg, std::size_t(raw + 2 * kSeg - (base + kSeg)));
    make_writable(base, kSegHeader);
    reinterpret_cast<Segment*>(base)->magic = kSegMagic;
    const uptr b = reinterpret_cast<uptr>(base);
    if (b >> 47) fatal("segment outside the 47-bit address space");
    std::atomic<u8*>& slot = g_seg_map[b >> 36];
    u8* m = slot.load(std::memory_order_acquire);
    if (!m) { m = static_cast<u8*>(map_or_die(std::size_t(1) << (36 - kSegShift), PROT_READ | PROT_WRITE)); slot.store(m, std::memory_order_release); }
    __atomic_store_n(&m[(b >> kSegShift) & ((1u << (36 - kSegShift)) - 1)], u8(1), __ATOMIC_RELEASE);
    g_bump = g_committed = base + kSegHeader;
    g_seg_end = base + kSeg;
}

inline char* new_block() {   // a fresh 64 KB, aligned to 64 KB
    std::lock_guard<std::mutex> g(g_lock);
    if (g_bump == g_seg_end) new_segment_locked();
    if (g_bump == g_committed) {
        std::size_t n = std::size_t(g_seg_end - g_committed);
        if (n > kCommitStep) n = kCommitStep;
        make_writable(g_committed, n);
        g_committed += n;
    }
    char* r = g_bump;
    g_bump += kBlock;
    return r;
}

inline char* new_run(u32 pages) {   // 1, 2, 4, 8 or 16 pages, aligned to its size
    if (pages == kRunMaxPages) return new_block();
    const unsigned k = unsigned(__builtin_ctz(pages));
    if (!t_carve_left[k]) { t_carve[k] = new_block(); t_carve_left[k] = kRunMaxPages / pages; }
    char* r = t_carve[k];
    t_carve[k] += std::size_t(pages) << kPageShift;
    --t_carve_left[k];
    return r;
}

inline u32 now_ms() {
    timespec ts;
#ifdef CLOCK_MONOTONIC_COARSE   // Linux: cheaper, and a few ms of precision is plenty
    clock_gettime(CLOCK_MONOTONIC_COARSE, &ts);
#else
    clock_gettime(CLOCK_MONOTONIC, &ts);
#endif
    return u32(u64(ts.tv_sec) * 1000 + u64(ts.tv_nsec) / 1000000) | 1;
}
inline std::size_t run_bytes(const BlockInfo* bi) { return std::size_t(bi->pages) << kPageShift; }

// The system's page size, which can be larger than HeapPool's 4 KB pages
// (16 KB on Apple's ARM Macs).
inline std::size_t os_page() {
    static const std::size_t n = [] { long v = ::sysconf(_SC_PAGESIZE); return v > 0 ? std::size_t(v) : kPage; }();
    return n;
}
inline void give_back(BlockInfo* bi) {
    // Only whole system pages can be given back, so on a system with larger pages
    // a run smaller than one keeps its memory; it is still reused for its type.
    const std::size_t os = os_page();
    const uptr lo = (reinterpret_cast<uptr>(bi->base) + os - 1) & ~uptr(os - 1);
    const uptr hi = (reinterpret_cast<uptr>(bi->base) + run_bytes(bi)) & ~uptr(os - 1);
#ifdef __linux__
    if (hi > lo) ::madvise(reinterpret_cast<void*>(lo), hi - lo, MADV_DONTNEED);
#else
    if (hi > lo) ::madvise(reinterpret_cast<void*>(lo), hi - lo, MADV_FREE);
#endif
    bi->released = 1;
    g_resident_pages.fetch_sub(bi->pages, std::memory_order_relaxed);
}

// Moves an empty run to p's spare list. It stays tagged to p, so only p (the
// same type) ever uses it again. With keep, its memory stays for a quick
// reuse and is given back later if it stays unused.
inline void release_block(Pool* p, BlockInfo* bi, bool keep) {
    Segment* s = reinterpret_cast<Segment*>(seg_base(bi->base));
    std::memset(reinterpret_cast<char*>(s->live) + (bi->base - reinterpret_cast<char*>(s)) / 128, 0, run_bytes(bi) / 128);
    std::memset(reinterpret_cast<char*>(s->dead) + (bi->base - reinterpret_cast<char*>(s)) / 128, 0, run_bytes(bi) / 128);
    bi->spare_next = p->spare;
    p->spare = bi;
    ++p->nspare;
    p->cap -= bi->slots;
    if (bi == p->cur) { p->cur = nullptr; p->bump = p->end = nullptr; }
    if (keep) { bi->released = 2; bi->empty_since = now_ms(); }
    else give_back(bi);
}

// Gives back the memory of p's resident spare runs unused for kEmptyMs (or all).
inline std::size_t give_back_spares(Pool* p, bool all) {
    std::size_t n = 0;
    u32 t = 0;
    for (BlockInfo* bi = p->spare; bi; bi = bi->spare_next) {
        if (bi->released != 2) continue;
        if (!all) { if (!t) t = now_ms(); if (t - bi->empty_since < kEmptyMs) continue; }
        give_back(bi);
        n += run_bytes(bi);
    }
    return n;
}

inline void set_trim_at(Pool* p) {
    const u64 floor = u64(p->per_block) * 16;   // nothing to gain below 16 full runs
    const u64 at = u64(p->cap) * 2 > floor ? u64(p->cap) * 2 : floor;
    p->trim_at = u32(at < 0xffffffffu ? at : 0xffffffffu);
}

inline std::size_t trim_walk(Pool* p, bool now, bool keep) {
    for (BlockInfo* bi = p->blocks; bi; bi = bi->next) bi->count = 0;
    for (void* q = p->free; q; q = link(*static_cast<void**>(q), q)) ++info_of(q)->count;
    if (p->cur) p->cur->count += u32(std::size_t(p->end - p->bump) / p->slot);   // slots never handed out
    // Pick the fully free runs first, rebuild the free list without their
    // slots, and only then give their memory back (their links live in it).
    std::size_t released = 0;
    u32 t_now = 0;
    for (BlockInfo* bi = p->blocks; bi; bi = bi->next) {
        if (bi->released) continue;
        if (bi->count != bi->slots) { bi->empty_since = 0; continue; }
        if (!now) {
            if (!t_now) t_now = now_ms();
            if (!bi->empty_since) { bi->empty_since = t_now; continue; }
            if (t_now - bi->empty_since < kEmptyMs) continue;
        }
        bi->count = ~u32(0);
        released += run_bytes(bi);
    }
    if (!released) return 0;
    void* keep_list = nullptr;
    void* tail_at = nullptr;
    for (void* q = p->free; q;) {
        void* nx = link(*static_cast<void**>(q), q);
        if (info_of(q)->count != ~u32(0)) {
            if (tail_at) *static_cast<void**>(tail_at) = q; else keep_list = q;
            tail_at = q;
        }
        q = nx;
    }
    if (tail_at) *static_cast<void**>(tail_at) = nullptr;
    for (void* q = keep_list; q;) {   // mask the kept links again
        void* nx = *static_cast<void**>(q);
        *static_cast<void**>(q) = link(nx, q);
        q = nx;
    }
    p->free = keep_list;
    for (BlockInfo* bi = p->blocks; bi; bi = bi->next)
        if (bi->count == ~u32(0)) { bi->count = 0; bi->empty_since = 0; release_block(p, bi, keep); }
    return keep ? 0 : released;
}

// Finds p's runs with no live object and moves them to the spare list.
// now: don't wait for a run to stay empty for kEmptyMs. keep: keep their
// memory for quick reuse instead of giving it back at once.
inline std::size_t trim(Pool* p, bool now, bool keep) {
    if (p->nblocks == p->nspare) return 0;
    if (p->live == 0 && now) {
        // Nothing of p's is alive on this thread: every run is empty.
        if (p->remote.load(std::memory_order_relaxed)) return trim_walk(p, now, keep);
        std::size_t released = 0;
        for (BlockInfo* bi = p->blocks; bi; bi = bi->next)
            if (!bi->released) { released += run_bytes(bi); bi->empty_since = 0; release_block(p, bi, keep); }
        p->free = nullptr;
        return keep ? 0 : released;
    }
    return trim_walk(p, now, keep);
}

inline void maybe_trim(Pool* p) {
    trim(p, false, false);
    give_back_spares(p, false);
    p->frees = 0;
    set_trim_at(p);
}

inline Pool* new_pool(std::size_t slot, std::size_t align, const void* key) {
    if (align < 16) align = 16;
    if (align > kPage) fatal("alignment too large for HeapPool");
    slot = (slot + align - 1) / align * align;
    if (slot < 16) slot = 16;
    if (slot > kMaxSlot) fatal("object too large for a HeapPool slot");
    const u32 i = g_next_pool.fetch_add(1);
    if (i >= kMaxPools) fatal("too many pools");
    if (!__atomic_load_n(&g_pool_chunks[i / kPoolChunk], __ATOMIC_ACQUIRE)) {
        std::lock_guard<std::mutex> g(g_lock);
        if (!g_pool_chunks[i / kPoolChunk])
            __atomic_store_n(&g_pool_chunks[i / kPoolChunk], static_cast<Pool*>(map_or_die(kPoolChunk * sizeof(Pool), PROT_READ | PROT_WRITE)), __ATOMIC_RELEASE);
    }
    Pool* p = ::new (pool_at(i)) Pool();
    p->slot = u32(slot);
    p->recip = u32((u64(1) << 32) / slot + 1);
    p->per_block = u32(kBlock / slot);
    u32 pages = 1;   // first run: the smallest that holds two objects
    while ((std::size_t(pages) << kPageShift) < 2 * slot && pages < kRunMaxPages) pages *= 2;
    p->next_pages = pages;
    p->owner = thread_token();
    p->key = key;
    p->index = i;
    set_trim_at(p);
    return p;
}

// A new run for p, its pages tagged to p for good.
inline BlockInfo* fresh_run(Pool* p) {
    const u32 pages = p->next_pages;
    char* base = new_run(pages);
    Segment* s = reinterpret_cast<Segment*>(seg_base(base));
    const std::size_t page = std::size_t(base - reinterpret_cast<char*>(s)) >> kPageShift;
    for (u32 j = 0; j < pages; ++j) s->tags[page + j] = ((p->index + 1) << 4) | j;
    BlockInfo* bi = &s->infos[page];
    bi->base = base;
    bi->pages = pages;
    bi->slots = u32((std::size_t(pages) << kPageShift) / p->slot);
    bi->released = 0;
    ++p->nblocks;
    if (p->next_pages < kRunMaxPages) p->next_pages *= 2;
    g_resident_pages.fetch_add(pages, std::memory_order_relaxed);
    return bi;
}

// An ordinary pool is out of slots: other threads' frees first, then a spare
// run, then a new one.
inline void* refill(Pool* p) {
    if (void* r = p->remote.exchange(nullptr, std::memory_order_acquire)) {
        --p->live;   // r was freed by another thread and is handed out again
        void* rest = *static_cast<void**>(r);
        while (rest) {
            void* nx = *static_cast<void**>(rest);
            *static_cast<void**>(rest) = link(p->free, rest);
            p->free = rest;
            --p->live;
            rest = nx;
        }
        return r;
    }
    BlockInfo* bi;
    if (p->spare) {
        bi = p->spare;
        p->spare = bi->spare_next;
        if (bi->released == 1) g_resident_pages.fetch_add(bi->pages, std::memory_order_relaxed);
        bi->released = 0;
        --p->nspare;
        p->cap += bi->slots;
    } else {
        bi = fresh_run(p);
        bi->next = p->blocks;
        p->blocks = bi;
        p->cap += bi->slots;
        set_trim_at(p);
    }
    p->cur = bi;
    p->bump = bi->base + p->slot;
    p->end = bi->base + std::size_t(bi->slots) * p->slot;
    return bi->base;
}

void scope_leave(std::size_t owned_mark, std::size_t touched_mark) noexcept;

// Doubles a thread's list, kept in its own mappings (not on the heap it
// serves). Every path that records something for a Scope comes through here
// first on each thread, so this is also where HeapPool plugs into Scope.
template <class E> void grow_list(E*& list, std::size_t& cap, std::size_t n) {
    const std::size_t nc = cap ? cap * 2 : 1024;
    void* m = ::mmap(nullptr, nc * sizeof(E), PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (m == MAP_FAILED) fatal("out of memory for a Scope's lists");
    if (list) { std::memcpy(m, list, n * sizeof(E)); ::munmap(list, cap * sizeof(E)); }
    list = static_cast<E*>(m);
    cap = nc;
    hk::leave.store(&scope_leave, std::memory_order_relaxed);
}
inline void grow_owned() { grow_list(t_own, t_own_cap, hk::owned); }

// An ordinary pool had a free inside this Scope: sweep it at the brace.
inline void record_touched(Pool* p) {
    p->scope_epoch = hk::epoch;
    const std::size_t n = hk::touched;
    if (n == t_touched_cap) grow_list(t_touched, t_touched_cap, n);
    t_touched[n] = Touch{p, nullptr, nullptr, nullptr, nullptr, 0, 0, 0, 0};
    hk::touched = n + 1;
}

// First use of a Scope pool since the innermost Scope opened: remember where
// its stack was.
inline void scope_mark(Pool* p) {
    p->scope_epoch = hk::epoch;
    const std::size_t n = hk::touched;
    if (n == t_touched_cap) grow_list(t_touched, t_touched_cap, n);
    t_touched[n] = Touch{p, p->cur, p->bump, p->floor, p->high, p->dead_from, p->mark, p->mark_depth, p->sweep_at};
    hk::touched = n + 1;
    // Slots the outer Scope deleted off the top stay its own, so that a pointer
    // it kept too long never finds an object of this one.
    if (p->high > p->bump) p->bump = p->high;
    p->high = nullptr;
    p->floor = p->bump;
    p->dead_from = p->dead_n;
    p->sweep_at = p->frees + p->per_block / 4 + 1;
    p->mark = u32(n + 1);
    p->mark_depth = hk::depth;
}

// A slot that scope_sweep found, or null. One that was popped off the stack in
// the meantime has its dead bit cleared: skip it. While some are left,
// scope_epoch is off, so that heap_new comes here.
inline void* scope_reuse(Pool* p) {
    while (p->dead_n != p->dead_from) {
        char* q = p->dead[--p->dead_n];
        if (!dead_test(q)) continue;
        dead_clear(q);
        --p->frees;
        p->scope_epoch = hk::epoch - 1;
        return q;
    }
    p->scope_epoch = hk::epoch;
    return nullptr;
}

__attribute__((noinline)) inline void* scope_alloc_slow(Pool* p) {
    if (p->mark_depth != hk::depth) scope_mark(p);   // else this Scope's mark is there already
    else if (void* q = scope_reuse(p)) return q;
    char* q = p->bump;
    if (q != p->end) { p->bump = q + p->slot; return q; }
    return scope_refill(p);
}

inline Pool* make_scope_pool(std::size_t slot, std::size_t align, const void* key) {
    Pool* p = new_pool(slot, align, key);
    p->owner = &g_scope_sentinel;      // every free takes the slow path to scope_free
    p->scope_thread = thread_token();
    p->trim_at = ~u32(0);
    return p;
}

// Deletes are about to move bump back.
TOPSTACK_HEAP_INLINE void note_high(Pool* p) { if (p->bump > p->high) p->high = p->bump; }

// Lists the deleted slots in [a, b), which lie in one run, the lowest last.
inline void list_dead(Pool* p, char* a, char* b) {
    Segment* s = reinterpret_cast<Segment*>(seg_base(a));
    const u64 lo = u64(a - reinterpret_cast<char*>(s)) >> 4;
    for (u64 hi = u64(b - reinterpret_cast<char*>(s)) >> 4; hi > lo;) {
        const u64 w = (hi - 1) >> 6;
        u64 bits = s->dead[w];
        if (hi & 63) bits &= (u64(1) << (hi & 63)) - 1;
        if (w == lo >> 6) bits &= ~u64(0) << (lo & 63);
        while (bits) {
            const u64 i = 63 - u64(__builtin_clzll(bits));
            bits &= ~(u64(1) << i);
            if (p->dead_n == p->dead_cap) grow_list(p->dead, p->dead_cap, p->dead_n);
            p->dead[p->dead_n++] = reinterpret_cast<char*>(s) + ((w * 64 + i) << 4);
        }
        hi = w << 6;
    }
}

// The stack needs a new run, but many slots are deleted: find those the
// innermost Scope owns. Only its own: a pointer kept too long then finds a T
// that lives as long as the old one did. The next sweep waits until a quarter
// as many slots as this one looked at are deleted, so sweeping costs little.
inline u32 sweep_after(const Pool* p, u64 others, u64 slots) {
    const u64 at = others + (slots > p->per_block ? slots : p->per_block) / 4 + 1;
    return u32(at < 0xffffffffu ? at : 0xffffffffu);
}
inline void scope_sweep(Pool* p) {
    const BlockInfo* first = t_touched[p->mark - 1].run;   // this Scope started at p->floor in this run, or at the bottom
    const std::size_t had = p->dead_n;
    u64 slots = 0;
    char* top = p->bump;
    for (const BlockInfo* c = p->cur;; c = c->next) {
        char* from = c == first ? p->floor : c->base;
        list_dead(p, from, top);
        slots += u64(top - from) / p->slot;
        if (c == first || !c->next) break;
        top = c->next->base + std::size_t(c->next->slots) * p->slot;
    }
    const u64 found = p->dead_n - had;
    p->sweep_at = sweep_after(p, p->frees > found ? p->frees - found : 0, slots);   // the rest are held for outer Scopes
}

// The Scope stack's run is full: use deleted slots, or push a spare run, or a
// new one, on top.
inline void* scope_refill(Pool* p) {
    if (p->frees >= p->sweep_at && p->cur && !p->has_dtor) {
        scope_sweep(p);
        if (void* q = scope_reuse(p)) return q;
    }
    BlockInfo* bi;
    if (p->spare) {
        bi = p->spare;
        p->spare = bi->spare_next;
        if (bi->released == 1) g_resident_pages.fetch_add(bi->pages, std::memory_order_relaxed);
        bi->released = 0;
        --p->nspare;
    } else {
        bi = fresh_run(p);
    }
    bi->next = p->cur;   // the run under it on the stack
    p->high = nullptr;
    p->cur = bi;
    p->bump = bi->base + p->slot;
    p->end = bi->base + std::size_t(bi->slots) * p->slot;
    return bi->base;
}

// Clears the dead bits of [a, b), which lie in one segment.
inline void clear_dead(char* a, char* b) {
    if (a >= b) return;
    Segment* s = reinterpret_cast<Segment*>(seg_base(a));
    u64 i = u64(a - reinterpret_cast<char*>(s)) >> 4;
    const u64 j = u64(b - reinterpret_cast<char*>(s)) >> 4;
    while (i < j && (i & 63)) { s->dead[i >> 6] &= ~(u64(1) << (i & 63)); ++i; }
    while (i + 64 <= j) { s->dead[i >> 6] = 0; i += 64; }
    while (i < j) { s->dead[i >> 6] &= ~(u64(1) << (i & 63)); ++i; }
}

// A Scope ends: p's stack goes back to the mark the Scope left. Runs above it
// become spares, kept for a quick reuse and given back if they stay unused.
// The bottom run stays, like a thread's stack. p->frees counts (at least) the
// slots held with their dead bit set; with none, no dead bits need clearing.
inline void rewind(const Touch& t) {
    Pool* p = t.p;
    p->dead_n = p->dead_from;   // this Scope's deleted slots go with it
    p->dead_from = t.dead_from;
    p->mark = t.prev_mark;
    p->mark_depth = t.prev_depth;
    p->sweep_at = t.sweep_at;
    BlockInfo* c = p->cur;
    BlockInfo* to = t.run;
    char* to_bump = t.bump;
    const bool bottom = !to;
    if (bottom) {
        if (!c) { p->floor = t.prev_floor; p->high = t.high; return; }
        to = c;
        while (to->next) to = to->next;
        to_bump = to->base;
    }
    const bool dead = p->frees != 0;
    if (c == to) {
        if (dead && p->bump > to_bump) clear_dead(to_bump, p->bump);
    } else {
        const u32 now = now_ms();
        do {
            if (dead) clear_dead(c->base, c->base + run_bytes(c));
            BlockInfo* below = c->next;
            c->spare_next = p->spare;
            p->spare = c;
            ++p->nspare;
            c->released = 2;
            c->empty_since = now;
            c = below;
        } while (c != to);
        p->cur = c;
        if (dead) clear_dead(to_bump, c->base + std::size_t(c->slots) * p->slot);
        give_back_spares(p, false);
    }
    p->bump = to_bump;
    p->end = c->base + std::size_t(c->slots) * p->slot;
    p->floor = t.prev_floor;
    p->high = t.high;
    if (bottom) p->frees = 0;
    else if (p->frees && !p->has_dtor) scope_pop_more(p);   // the newest slot left is never a deleted one
}

// True when the owned entry at the end of the list is q's, from this Scope.
inline bool owned_tail_is(void* q) {
    const std::size_t n = hk::owned;
    return n && t_own[n - 1].obj == q && t_own[n - 1].depth == hk::depth;
}

// A Scope pool object was deleted (its destructor has run). On top of the
// stack, its slot is reused now, with any deleted ones just under it, but not
// below the mark of the innermost Scope that used this pool. Otherwise its
// slot is held until its Scope ends, or until that Scope's stack would grow and
// scope_sweep finds it (types without a destructor).
inline void scope_free(Pool* p, void* q) {
    char* c = static_cast<char*>(q);
    if (t_leaving || c + p->slot != p->bump) { scope_hold(p, q); return; }
    char* lim = p->cur->base;
    if (p->floor > lim && p->floor <= p->bump) lim = p->floor;
    if (c < lim) { scope_hold(p, q); return; }
    if (p->has_dtor) {
        if (!owned_tail_is(q)) { scope_hold(p, q); return; }
        --hk::owned;
    }
    note_high(p);
    for (;;) {
        p->bump = c;
        c -= p->slot;
        if (c < lim || !dead_test(c)) break;
        if (p->has_dtor) {
            if (!owned_tail_is(c)) break;
            --hk::owned;
        }
        dead_clear(c);
        --p->frees;
    }
}

// After popping the top, reuse deleted slots just under it too.
inline void scope_pop_more(Pool* p) {
    char* lim = p->cur->base;
    if (p->floor > lim && p->floor <= p->bump) lim = p->floor;
    note_high(p);
    for (char* c = p->bump - p->slot; c >= lim && dead_test(c); c -= p->slot) {
        dead_clear(c);
        --p->frees;
        p->bump = c;
    }
}

// q goes on its pool's free list now. Inside a Scope, the pool is swept when
// the Scope ends.
inline void free_now(Pool* p, void* q) {
    --p->live;
    *static_cast<void**>(q) = link(p->free, q);
    p->free = q;
    if (hk::depth && p->scope_epoch != hk::epoch) record_touched(p);
    if (TOPSTACK_HEAP_UNLIKELY(++p->frees >= p->trim_at)) maybe_trim(p);
}

// Escape entries at the end of the owned list that the innermost Scope owns
// and that are already deleted: their slots can be reused now.
inline void pop_dead_tail() {
    const std::size_t d = hk::depth;
    std::size_t n = hk::owned;
    while (n) {
        const Owned& e = t_own[n - 1];
        if (e.depth != d || (e.obj && (e.pool->owner == &g_scope_sentinel || live_test(e.obj)))) break;
        if (e.obj) { dead_clear(e.obj); free_now(e.pool, e.obj); }
        --n;
    }
    hk::owned = n;
}

// A delete from an ordinary pool while a Scope is open.
inline void free_in_scope(Pool* p, void* q) {
    if (live_test(q)) {
        // An Escape object deleted before its Scope ends (its destructor has
        // run). Its slot is kept until the Scope ends, unless it is the
        // newest thing the Scope owns.
        live_clear(q);
        dead_set(q);
        if (!t_leaving) pop_dead_tail();
        return;
    }
    if (TOPSTACK_HEAP_UNLIKELY(dead_test(q))) {
        if (t_leaving) return;
        double_delete();
    }
    free_now(p, q);
}

// A Scope is ending: destroy what it owns that has a destructor, newest first,
// then free the slots of Escape objects it owns. hk::depth still counts it;
// d is the depth outside it.
inline void leave_owned(std::size_t owned_mark, std::size_t d) {
    const bool was = t_leaving;
    t_leaving = true;
    // Destructors may delete objects this Scope owns (skipped once destroyed)
    // or make new ones, which it also owns: destroy those too.
    std::size_t lo = owned_mark, n = hk::owned;
    for (;;) {
        for (std::size_t i = n; i-- > lo;) {
            const Owned e = t_own[i];   // copy: a destructor may grow the list
            if (!e.obj || e.depth <= d) continue;
            if (e.pool->owner == &g_scope_sentinel) {
                if (dead_test(e.obj)) continue;
                ++e.pool->frees;
            } else {
                if (!live_test(e.obj)) continue;
                live_clear(e.obj);
            }
            dead_set(e.obj);
            if (e.dtor) e.dtor(e.obj);
        }
        if (hk::owned == n) break;
        lo = n;
        n = hk::owned;
    }
    t_leaving = was;
    std::size_t w = owned_mark;
    for (std::size_t i = owned_mark; i < n; ++i) {
        Owned& e = t_own[i];
        if (!e.obj) continue;
        if (e.depth <= d) { t_own[w++] = e; continue; }   // an outer Scope's: keep
        if (e.pool->owner != &g_scope_sentinel) { dead_clear(e.obj); free_now(e.pool, e.obj); }
    }
    hk::owned = w;
}

// Called by heap_hook::exit at a Scope's closing brace.
inline void scope_leave(std::size_t owned_mark, std::size_t touched_mark) noexcept {
    const std::size_t d = hk::depth - 1;
    if (hk::owned != owned_mark) leave_owned(owned_mark, d);
    for (std::size_t i = hk::touched; i-- > touched_mark;) {
        const Touch& t = t_touched[i];
        Pool* p = t.p;
        if (p->owner == &g_scope_sentinel) { rewind(t); continue; }
        if (p->owner != thread_token()) continue;
        trim(p, true, true);
        p->frees = 0;
        set_trim_at(p);
    }
    hk::touched = touched_mark;
    ++hk::epoch;
}

// Checks before a destructor runs, for pools this thread doesn't plainly own.
// True: skip this delete (a destructor deleting what its Scope already destroyed).
inline bool pre_delete_slow(Pool* p, void* q) {
    if (p->owner == &g_scope_sentinel) {
        if (p->scope_thread != thread_token()) fatal("an object a Scope owns was deleted on another thread");
        const BlockInfo* bi = info_of(q);
        if (bi->released || (bi == p->cur && static_cast<char*>(q) >= p->bump))
            fatal("delete of an object whose Scope has ended, or that was already deleted");
        if (dead_test(q)) {
            if (t_leaving) return true;
            double_delete();
        }
        return false;
    }
    if (live_test(q)) fatal("an object a Scope owns was deleted on another thread");
    return false;
}

// A free that isn't a plain one on the owning thread.
inline void free_slow(Pool* p, void* q) {
    if (p->owner == &g_scope_sentinel) { scope_free(p, q); return; }
    if (live_test(q)) fatal("an object a Scope owns was deleted on another thread");
    // Another thread's pool: push q on its remote list; it takes them back in refill.
    void* head = p->remote.load(std::memory_order_relaxed);
    do *static_cast<void**>(q) = head;
    while (!p->remote.compare_exchange_weak(head, q, std::memory_order_release, std::memory_order_relaxed));
}

} // namespace detail

inline std::size_t heap_trim() {
    namespace d = detail;
    std::size_t total = 0;
    const d::u32 n = d::g_next_pool.load();
    for (d::u32 i = 0; i < n; ++i) {
        d::Pool* p = d::pool_at(i);
        if (p->owner == d::thread_token()) {
            total += d::trim(p, true, false);
            total += d::give_back_spares(p, true);
            p->frees = 0;
            d::set_trim_at(p);
        } else if (p->owner == &d::g_scope_sentinel && p->scope_thread == d::thread_token()) {
            total += d::give_back_spares(p, true);
        }
    }
    return total;
}

inline std::size_t heap_resident_bytes() { return detail::g_resident_pages.load() << detail::kPageShift; }

} // namespace topstack
