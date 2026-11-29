// The one thing that changes between the *_arena.cpp programs: where their nodes come
// from. Every program is the same code, with 8-byte pointers, built once per arena:
//   ARENA 0  topstack: Stack::alloc on the thread's plain stack; a Region is a Scope.
//   ARENA 1  Bloomberg's bdlma::SequentialPool (BDE 4.39.0.0), its fastest allocator
//            (non-virtual); a Region rewind()s it when it ends.
//   ARENA 2  std::pmr::monotonic_buffer_resource, as it is usually used: memory from
//            new/delete in growing chunks; a Region is a new resource.
//   ARENA 3  (calc only) std::pmr::monotonic_buffer_resource on one buffer reused by
//            every Region, its fastest form: each Region's resource starts on it.
// A Region is the lifetime of one short-lived structure (one input in calc): what it
// allocated is freed when it ends. alloc never returns null: out of memory aborts or
// throws, as each library does.
#pragma once
#include <cstddef>
#include <cstdlib>
#include <new>
#include <utility>

#ifndef ARENA
#define ARENA 0
#endif

#if ARENA == 0
#include <topstack/stack.hpp>
namespace arena {
inline topstack::Stack* S;
inline void init() { S = &topstack::plain_stack(); }
inline void* alloc(std::size_t n, std::size_t a) {
    void* p = S->alloc(n, a);
    if (!p) [[unlikely]] std::abort();
    return p;
}
struct Region { topstack::Scope scope{*S}; };
inline const char* name = "topstack";
}
#elif ARENA == 1
#include <bdlma_sequentialpool.h>
namespace arena {
inline BloombergLP::bdlma::SequentialPool* P;
inline void init() { static BloombergLP::bdlma::SequentialPool pool; P = &pool; }
// SequentialPool aligns each block naturally for its size (a 21-byte block is aligned
// to 1), so the size is rounded up to the alignment the node needs, as the other
// arenas do it for the start of the next block.
inline void* alloc(std::size_t n, std::size_t a) { return P->allocate((n + a - 1) & ~(a - 1)); }
// calc's per-input trees are the only things in the pool, so a rewind frees exactly them.
struct Region { ~Region() { P->rewind(); } };
inline const char* name = "BDE SequentialPool";
}
#elif ARENA == 2 || ARENA == 3
#include <memory_resource>
namespace arena {
inline std::pmr::monotonic_buffer_resource* R;
inline void init() { static std::pmr::monotonic_buffer_resource r; R = &r; }
inline void* alloc(std::size_t n, std::size_t a) { return R->allocate(n, a); }
#if ARENA == 2
struct Region {
    std::pmr::monotonic_buffer_resource r;
    std::pmr::monotonic_buffer_resource* saved = R;
    Region() { R = &r; }
    ~Region() { R = saved; }
};
#else
alignas(std::max_align_t) inline char buffer[1 << 16];
struct Region {
    std::pmr::monotonic_buffer_resource r{buffer, sizeof buffer, std::pmr::new_delete_resource()};
    std::pmr::monotonic_buffer_resource* saved = R;
    Region() { R = &r; }
    ~Region() { R = saved; }
};
#endif
inline const char* name = "std::pmr monotonic";
}
#endif

namespace arena {
// Allocates room for a T plus `extra` bytes after it and constructs the T there.
template <class T, class... A> T* make_extra(std::size_t extra, A&&... a) {
    return new (alloc(sizeof(T) + extra, alignof(T))) T{std::forward<A>(a)...};
}
template <class T, class... A> T* make(A&&... a) { return make_extra<T>(0, std::forward<A>(a)...); }
}
