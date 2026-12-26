// heap_hook.hpp: what a topstack::Scope tells HeapPool when it opens and closes.
//
// A Scope bumps two counters when it opens and saves two more. When it closes,
// it calls HeapPool only if HeapPool recorded something while it was open: an
// object with a destructor made with topstack::heap_new (which the Scope
// destroys), a type's Scope stack it used (which it rewinds), or a pool that had
// frees (which it sweeps). A program without HeapPool pays a few thread-local
// adds and compares per Scope and never calls anything.
#pragma once
#include <atomic>
#include <cstddef>

namespace topstack::heap_hook {

inline thread_local unsigned depth = 0;        // Scopes open on this thread
inline thread_local unsigned epoch = 0;        // bumped by each Scope that opens
inline thread_local std::size_t owned = 0;     // entries in HeapPool's owned list
inline thread_local std::size_t touched = 0;   // entries in HeapPool's list of stacks to

// Set by each thread that uses HeapPool, always to the same function. Atomic, so that two threads setting it at once is not a data race;
// relaxed, because a thread calls it only after setting it itself.
using Leave = void (*)(std::size_t owned_mark, std::size_t touched_mark) noexcept;
inline std::atomic<Leave> leave{nullptr};

struct Mark {
    std::size_t owned;
    std::size_t touched;
};

inline Mark enter() noexcept {
    ++depth;
    ++epoch;
    return {owned, touched};
}

inline void exit(const Mark& m) noexcept {
    if ((owned != m.owned) | (touched != m.touched)) [[unlikely]] {
        if (const Leave f = leave.load(std::memory_order_relaxed)) f(m.owned, m.touched);
    }
    --depth;
}

} // topstack::heap_hook
