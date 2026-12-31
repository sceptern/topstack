// queue.hpp: Queue, how threads that each own their data talk to each other.
//
//   topstack::Queue<Request> in(1024);           // room for 1024
//   in.push(Request{id, value});                 // waits while it is full;  false once it is closed
//   Request r;
//   while (in.pop(r)) handle(r);                 // waits while it is empty; false once it is closed and empty
//   in.close();                                  // no more: everyone waiting goes on
//
// Any number of threads may push and pop. Values are copied in and out, and nothing else is shared, so T is a plain value: numbers and
// structs of them. A pointer in a T is copied as it is; what it points to is still one thread's at a time.
#pragma once
#include <topstack/stack.hpp>

#include <atomic>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <thread>
#include <type_traits>

namespace topstack {

namespace detail {
// std::atomic_thread_fence(seq_cst), for the one on Queue's fast path. For it Clang 18 emits mfence,
// which takes about twice as long as a locked instruction that changes nothing (what GCC emits), and
// orders ordinary memory just the same. ThreadSanitizer can't see into assembly, so it gets the plain one.
#if defined(__SANITIZE_THREAD__)
#  define TOPSTACK_PLAIN_FENCE 1
#elif defined(__has_feature)
#  if __has_feature(thread_sanitizer)
#    define TOPSTACK_PLAIN_FENCE 1
#  endif
#endif
inline void full_fence() {
#if defined(__x86_64__) && defined(__GNUC__) && !defined(TOPSTACK_PLAIN_FENCE)
    __asm__ __volatile__("lock; orl $0, -4(%%rsp)" ::: "memory", "cc");
#else
    std::atomic_thread_fence(std::memory_order_seq_cst);
#endif
}
#undef TOPSTACK_PLAIN_FENCE
} // namespace detail

template <class T>
class Queue {
    static_assert(std::is_trivially_copyable_v<T> && std::is_default_constructible_v<T>, "a Queue copies its values: use numbers and plain structs");

public:
    // Room for at least `room` values, rounded up to a power of two, and at least 2.
    explicit Queue(std::size_t room) : mask_(std::bit_ceil(room < 2 ? std::size_t(2) : room) - 1), cells_(new Cell[mask_ + 1]) {
        for (std::size_t i = 0; i <= mask_; ++i) cells_[i].turn.store(i, std::memory_order_relaxed);
    }
    Queue(const Queue&) = delete;
    Queue& operator=(const Queue&) = delete;

    // Waits while the queue is full. False, and nothing pushed, once it is closed.
    bool push(const T& v) { return wait_for(room_, [&] { return try_push(v); }, [&] { return closed(); }, [&] { return a_quarter_free(); }); }

    // Waits while the queue is empty. False once it is closed and everything in it has been taken.
    bool pop(T& v) {
        // A push that finished before close() is never lost: after closed() is seen, one more look.
        return wait_for(items_, [&] { return try_pop(v); }, [&] { return closed() && empty(); }, [] { return true; });
    }

    // False if the queue is full or closed.
    bool try_push(const T& v) {
        std::size_t at = tail_.load(std::memory_order_relaxed);
        for (;;) {
            if (at & kClosed) return false;
            Cell& c = cells_[at & mask_];
            const std::intptr_t d = std::intptr_t(c.turn.load(std::memory_order_acquire) - at);
            if (d == 0) {
                if (tail_.compare_exchange_weak(at, at + 1, std::memory_order_relaxed)) {
                    c.value = v;
                    c.turn.store(at + 1, std::memory_order_release);
                    items_.tell();
                    return true;
                }
            } else if (d < 0) return false;
            else at = tail_.load(std::memory_order_relaxed);
        }
    }

    // False if there is nothing to take.
    bool try_pop(T& v) {
        std::size_t at = head_.load(std::memory_order_relaxed);
        for (;;) {
            Cell& c = cells_[at & mask_];
            const std::intptr_t d = std::intptr_t(c.turn.load(std::memory_order_acquire) - (at + 1));
            if (d == 0) {
                if (head_.compare_exchange_weak(at, at + 1, std::memory_order_relaxed)) {
                    v = c.value;
                    c.turn.store(at + mask_ + 1, std::memory_order_release);
                    room_.tell();
                    return true;
                }
            } else if (d < 0) return false;
            else at = head_.load(std::memory_order_relaxed);
        }
    }

    // No more pushes. What is in the queue can still be taken.
    void close() {
        tail_.fetch_or(kClosed, std::memory_order_seq_cst);
        items_.tell_all();
        room_.tell_all();
    }
    bool closed() const { return tail_.load(std::memory_order_acquire) & kClosed; }

private:
    static constexpr std::size_t kClosed = std::size_t(1) << 63;        // in tail_, so that no push can start after it is set
    struct Cell { std::atomic<std::size_t> turn; T value; };

    // Threads waiting for something to change. Telling costs one load when nobody waits. Otherwise it wakes one thread, and only if none is
    // being woken already: that one takes what it needs and passes the news on. Waking all of them at every value would have them race for
    // one place and go back to sleep.
    struct alignas(64) Bell {
        std::atomic<std::uint32_t> rung{0}, waiting{0};
        std::atomic<bool> ringing{false};
        void tell() {
            detail::full_fence();        // the value first, then the look at who waits
            if (waiting.load(std::memory_order_relaxed) && !ringing.exchange(true, std::memory_order_seq_cst)) {
                rung.fetch_add(1, std::memory_order_seq_cst);
                rung.notify_one();
            }
        }
        void tell_all() { rung.fetch_add(1, std::memory_order_seq_cst); rung.notify_all(); }
    };

    // Everything pushed has been taken: also true of a push that has its place but hasn't written yet, so pop doesn't give up on it.
    bool empty() const { return head_.load(std::memory_order_acquire) == (tail_.load(std::memory_order_acquire) & ~kClosed); }

    bool a_quarter_free() const {
        const std::size_t taken = head_.load(std::memory_order_relaxed), pushed = tail_.load(std::memory_order_relaxed);
        return (pushed & kClosed) || pushed - taken <= mask_ + 1 - (mask_ + 1) / 4;
    }

    template <class Try, class Done, class Enough>
    static bool wait_for(Bell& bell, const Try& attempt, const Done& done, const Enough& enough) {
        for (int s = 0; s < 200; ++s) {
            if (attempt()) return true;
            if (done()) return attempt();
            if (s > 50) std::this_thread::yield();
        }
        bell.waiting.fetch_add(1, std::memory_order_seq_cst);
        bool got, end;
        for (;;) {
            // In this order: a ring after the first line ends the wait, and one before the second is let go, so the next one is heard.
            const std::uint32_t seen = bell.rung.load(std::memory_order_seq_cst);
            bell.ringing.exchange(false, std::memory_order_seq_cst);
            std::atomic_thread_fence(std::memory_order_seq_cst);
            got = attempt(); end = !got && done();
            if (got || end) break;
            bell.rung.wait(seen, std::memory_order_seq_cst);
            // Awake, and so far the only one: let some room build up, so that one waking serves many pushes.
            for (int s = 0; s < 1000 && !enough(); ++s) std::this_thread::yield();
        }
        bell.waiting.fetch_sub(1, std::memory_order_seq_cst);
        bell.tell();                             // there may be more, and others waiting for it
        return got || attempt();
    }

    const std::size_t mask_;
    std::unique_ptr<Cell[]> cells_;
    alignas(64) std::atomic<std::size_t> head_{0};
    alignas(64) std::atomic<std::size_t> tail_{0};
    Bell items_, room_;
};

} // namespace topstack
