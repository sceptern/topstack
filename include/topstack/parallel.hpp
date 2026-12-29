// parallel.hpp: loops that use every core, with nothing shared to go wrong.
//
//   topstack::parallel_for(out, [&](std::size_t i, int& slot) { slot = work(in[i]); });
//   long long total = topstack::parallel_sum(n, [&](std::size_t i) { return cost(in[i]); });
//   topstack::update_all(accounts, n,
//       [&](std::size_t i, topstack::Changes<int>& change) { change(to[i], amount[i]); },   // read, and ask for changes
//       [](Account& a, int amount) { a.balance += amount; });                               // make one change
//
// The rule is one line through memory. Everything from before the call is read-only inside it, everything a task makes is its own, and
// the only older thing it writes is the piece it was handed: its slot, or the one item a change is for. Then no two threads touch the
// same thing, there are no locks, and the result is the one an ordinary loop gives, whatever the number of threads.
//
// What a task makes outside a Scope of its own belongs to the caller's Scope, as in an ordinary loop: a task can build a whole tree with
// make and put a pointer to it in its slot. Nothing is copied: each worker builds on a stack that the calling thread owns, and the
// caller's Scope frees that whole frame at its brace. Open a Scope in the body for temporary objects; they end with it. (heap_new and
// Escape are not handed over yet: their objects must not outlive the task.) `fail` must not leave the body. A parallel call inside a
// task runs on that task's thread.
//
// Threads start at the first call that needs them, keep running between calls, and sleep when there is nothing to do.
// set_parallel_threads(n), or TOPSTACK_THREADS=n, sets how many are used, the calling thread included.
#pragma once
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <mutex>
#include <thread>
#include <type_traits>
#include <vector>

// How long, in microseconds, the calling thread works alone before it wakes the others. 0: wake them at once (used by tests).
#ifndef TOPSTACK_PARALLEL_ALONE
#define TOPSTACK_PARALLEL_ALONE 20
#endif

namespace topstack {
namespace detail::parallel {

inline void pause() {
#if defined(__x86_64__) || defined(__i386__)
    __builtin_ia32_pause();
#elif defined(__aarch64__)
    __asm__ __volatile__("yield");
#endif
}

inline thread_local bool inside = false;        // this thread is running a task

// The frames of a calling thread: one stack for each worker, on which that worker makes things while it works for this thread. The caller
// owns them, so nothing has to be handed over when a call ends. Its Scopes are LIFO and so are its calls, so each frame is rewound like
// any stack: a call that leaves something on one puts a note on the caller's plain stack, and the end of the caller's Scope takes the
// frame back to where it was before the call.
class Frames;
inline thread_local Frames* frames = nullptr;    // null again once the thread is ending
inline thread_local bool frames_gone = false;   // set once this thread's Frames has been destroyed
class Frames {
public:
    static Frames& mine() { static thread_local Frames f; return f; }
    Frames() { frames = this; }
    ~Frames() { while (!kept_.empty()) drop(); frames = nullptr; frames_gone = true; }
    Frames(const Frames&) = delete;
    Frames& operator=(const Frames&) = delete;

    void open(unsigned threads) {
        if (frames_.size() < threads) frames_.resize(threads);           // number 0, the caller, uses its own plain stack
        was_.clear();
        for (auto& f : frames_) was_.push_back(f ? f->mark() : Stack::Mark{0, 0, nullptr});
    }
    // For worker t, on its own thread.
    Stack* of(unsigned t) {
        if (!frames_[t]) { frames_[t] = Stack::create().stack; if (!frames_[t]) rule_violation("the OS refused to reserve a stack for a worker"); }
        return frames_[t].get();
    }
    void close() {
        for (std::size_t t = 1; t < frames_.size(); ++t) {
            Stack* f = frames_[t].get();
            if (!f || (f->used() == was_[t].top_ && f->note_count() == was_[t].notes)) continue;
            kept_.push_back({f, {was_[t].top_, was_[t].notes, f}});
            plain_stack().add_cleanup(nullptr, [](void*) { if (frames) frames->drop(); });
        }
    }

private:
    struct Kept { Stack* stack; Stack::Mark mark; };
    void drop() { const Kept k = kept_.back(); kept_.pop_back(); k.stack->rewind(k.mark); }
    std::vector<std::unique_ptr<Stack>> frames_;
    std::vector<Stack::Mark> was_;
    std::vector<Kept> kept_;
};

inline int lent_here() { const StackSet* s = topstack::detail::default_owner.set; return s ? s->lent() : 0; }

// Around a piece whose results stay: heap_new objects still end with the piece, make's don't.
struct HeapOnly { heap_hook::Mark m = heap_hook::enter(); HeapOnly() = default; HeapOnly(const HeapOnly&) = delete; ~HeapOnly() { heap_hook::exit(m); } };

// The worker threads. run(job, arg) calls job(arg, t) once for each t below threads(), t = 0 on the calling thread, and returns when
// all are done. A worker looks for the next job for a moment before it sleeps, so rounds that follow each other start quickly.
class Workers {
public:
    using Job = void (*)(void*, unsigned) noexcept;

    static Workers& get() { static Workers w; return w; }

    unsigned threads() const { return want_.load(std::memory_order_relaxed); }

    void set(unsigned n) {
        std::lock_guard g(busy);
        want_.store(n < 1 ? 1 : n > 256 ? 256 : n, std::memory_order_relaxed);
    }

    // busy is held by the caller.
    void run(Job job, void* arg, unsigned n) {
        while (team_.size() + 1 < n) { const unsigned t = unsigned(team_.size()) + 1; team_.emplace_back([this, t, seen = round_.load()] { work(t, seen); }); }
        job_ = job; arg_ = arg;
        left_.store(n - 1, std::memory_order_relaxed);
        round_.store(next(n), std::memory_order_seq_cst);
        if (asleep_.load(std::memory_order_seq_cst)) round_.notify_all();
        job(arg, 0);
        for (int s = 0; left_.load(std::memory_order_acquire); ++s) { if (s < kSpins) pause(); else std::this_thread::yield(); }
    }

    // The threads are still looking for work after the round before, so a round costs next to nothing to start. busy is held.
    bool awake(unsigned n) const { return round_.load(std::memory_order_relaxed) && team_.size() + 1 >= n && !asleep_.load(std::memory_order_relaxed); }

    // How far each thread's share of a round has been taken, a cache line each. busy is held.
    struct alignas(64) Taken { std::atomic<std::uint32_t> next{0}; };
    Taken taken[256];

    std::chrono::steady_clock::time_point ended{};         // when the last parallel_for or parallel_sum was done. busy is held.

    std::mutex busy;

    ~Workers() {
        stop_.store(true, std::memory_order_relaxed);
        round_.store(next(0), std::memory_order_seq_cst);
        round_.notify_all();
        for (auto& t : team_) t.join();
    }

private:
    static constexpr int kSpins = 4000;          // some 20 to 100 microseconds, by processor

    Workers() {
        const char* e = std::getenv("TOPSTACK_THREADS");
        const int asked = e ? std::atoi(e) : 0;
        const unsigned n = asked > 0 ? unsigned(asked) : std::thread::hardware_concurrency();
        want_ = n < 1 ? 1 : n > 256 ? 256 : n;
    }

    // A round is a count and the number of threads it is for, in one word: a thread that isn't part of it must not look at the job, which
    // by then can be the next round's. A thread that is part of it can't miss it, because the caller waits for it.
    std::uint64_t next(unsigned n) const { return ((round_.load(std::memory_order_relaxed) >> 16) + 1) << 16 | n; }

    void work(unsigned t, std::uint64_t seen) {
        inside = true;
        for (;;) {
            for (int s = 0; s < kSpins && round_.load(std::memory_order_acquire) == seen; ++s) pause();
            while (round_.load(std::memory_order_acquire) == seen) {
                asleep_.fetch_add(1, std::memory_order_seq_cst);
                round_.wait(seen, std::memory_order_seq_cst);
                asleep_.fetch_sub(1, std::memory_order_seq_cst);
            }
            seen = round_.load(std::memory_order_acquire);
            if (stop_.load(std::memory_order_relaxed)) return;
            if (t < (seen & 0xffff)) { job_.load(std::memory_order_relaxed)(arg_.load(std::memory_order_relaxed), t); left_.fetch_sub(1, std::memory_order_release); }
        }
    }

    std::vector<std::thread> team_;
    std::atomic<unsigned> want_{1};
    std::atomic<Job> job_{nullptr};
    std::atomic<void*> arg_{nullptr};
    std::atomic<bool> stop_{false};
    alignas(64) std::atomic<std::uint64_t> round_{0};
    std::atomic<unsigned> asleep_{0};
    alignas(64) std::atomic<unsigned> left_{0};
};

// Calls some(at) on this thread, which does some work and returns where it got to, until all of n is done or about 20 microseconds
// have passed. Returns where it stopped: what is left is worth waking the others for.
template <class Own, class F>
std::size_t alone(std::size_t n, std::chrono::nanoseconds& took, const F& some) {
    using Clock = std::chrono::steady_clock;
    const auto start = Clock::now();
    const bool was = inside; inside = true;
    std::size_t at = 0;
    for (took = {}; at < n && took < std::chrono::microseconds(TOPSTACK_PARALLEL_ALONE); took = Clock::now() - start) { Own own; at = some(at); }
    inside = was;
    return at;
}

// Pieces 0 to n-1, each run once by whichever thread is free: more pieces than threads, so a slow one holds nobody up.
// Own is what surrounds a piece: Scope, if nothing a piece makes may stay, or HeapOnly.
// Shares: every thread has a share of neighbouring pieces and takes those first, then what is left of the others' shares.
template <class Own, bool Shares = false, class F>
void pieces(std::size_t n, unsigned threads, const F& f) {
    struct Shared { const F& f; std::size_t n; Frames* to; unsigned threads; Workers::Taken* taken; alignas(64) std::atomic<std::size_t> next{0}; } s{f, n, nullptr, threads, Workers::get().taken};
    if constexpr (Shares) for (unsigned t = 0; t < threads; ++t) s.taken[t].next.store(0, std::memory_order_relaxed);
    if constexpr (std::is_same_v<Own, HeapOnly>) {
        // A call from another thread-local's destructor, after this thread's Frames is gone: run every piece here, as with one thread.
        if (frames_gone) { for (std::size_t k = 0; k < n; ++k) { Own own; f(k); } return; }
        s.to = &Frames::mine(); s.to->open(threads);
    }
    Workers::get().run([](void* p, unsigned t) noexcept {
        Shared& s = *static_cast<Shared*>(p);
        const bool was = inside; inside = true;
        Stack* const mine = topstack::detail::plain_cache;
        const std::size_t notes = t && s.to ? s.to->of(t)->note_count() : 0;
        const int lent = t && s.to ? lent_here() : 0;
        if (t && s.to) topstack::detail::plain_cache = s.to->of(t);        // make goes to the caller's frame for this worker
        if constexpr (Shares) {
            for (unsigned j = 0, o = t; j < s.threads; ++j, o = o + 1 < s.threads ? o + 1 : 0) {
                const std::size_t first = s.n * o / s.threads, many = s.n * (o + 1) / s.threads - first;
                std::atomic<std::uint32_t>& next = s.taken[o].next;
                if (j && next.load(std::memory_order_relaxed) >= many) continue;
                for (std::size_t k; (k = next.fetch_add(1, std::memory_order_relaxed)) < many;) { Own own; s.f(first + k); }
            }
        } else for (std::size_t k; (k = s.next.fetch_add(1, std::memory_order_relaxed)) < s.n;) { Own own; s.f(k); }
        if (t && s.to) {
#if defined(TOPSTACK_PREFAULT) && defined(__linux__)
            os::Prefaulter::drain_this_thread();
#endif
            topstack::detail::plain_cache = mine;
            // An object that stays is destroyed on the caller's thread, but a GrowBuf's stack goes back to the thread that lent it.
            if (s.to->of(t)->note_count() > notes && lent_here() > lent) rule_violation("a task kept an object with a GrowBuf in it: make the buffer in the caller, or keep plain objects");
        }
        inside = was;
    }, &s, threads);
    if (s.to) s.to->close();
}

// The threads a call may use: one inside a task, or while another thread's call has them.
struct Hold {
    std::unique_lock<std::mutex> lock;
    unsigned threads = 1;
    Hold() {
        if (inside) return;
        Workers& w = Workers::get();
        if (w.threads() > 1) { lock = std::unique_lock(w.busy, std::try_to_lock); if (lock) threads = w.threads(); }
    }
};

inline constexpr std::size_t kLine = 64;

// Runs step(from, to) over 0 to n. Where the other threads are asleep, the calling thread starts alone and wakes them only if, after
// some 20 microseconds, there still looks to be work for 100 more: a short loop costs what an ordinary one does. Where they are awake from
// a loop just before, all start at once. Elements are cut at `lead` plus a multiple of `unit`, the edges of cache lines: the empty gap
// between two channels, so that two threads never write to one line. Where one element takes long, or there are few, single elements are
// handed out.
template <class Own, class F>
void spread(std::size_t n, std::size_t lead, std::size_t unit, const F& step) {
    if (!n) return;
    Hold h;
    if (h.threads == 1) { Own own; step(std::size_t(0), n); return; }
    using Clock = std::chrono::steady_clock;
    struct Ends { ~Ends() { Workers::get().ended = Clock::now(); } } ends;
    const std::size_t threads = h.threads;
    std::size_t at = 0;
    if (!Workers::get().awake(h.threads)) {
        // Loops one right after another: the others stay awake once they are, so waking them pays sooner.
        const double worth = Clock::now() - Workers::get().ended < std::chrono::microseconds(50) ? 20000 : 100000;
        std::chrono::nanoseconds took;
        // Never much at once: the elements to come may take far longer than those before them.
        std::size_t k = 1;
        const std::size_t most = n / (threads * 64) > 512 ? n / (threads * 64) : 512;
        auto some = [&](std::size_t from) { const std::size_t to = k < n - from ? from + k : n; if (k < most) k *= 2; step(from, to); return to; };
        at = alone<Own>(n, took, some);
        // Waking the others can take 100 microseconds. If the rest looks shorter than that, by the elements just done, go on alone.
        if (TOPSTACK_PARALLEL_ALONE > 0) {
            const bool was = inside; inside = true;
            for (double each = at ? double(took.count()) / double(at) : 0; at < n && each * double(n - at) < worth;) {
                const std::size_t from = at;
                const auto start = Clock::now();
                { Own own; at = some(at); }
                const std::chrono::nanoseconds t = Clock::now() - start;
                took += t;
                each = double(t.count()) / double(at - from);
            }
            inside = was;
        }
        if (at >= n) return;
        if (at && std::size_t(took.count()) / at * unit > 5000) { unit = 1; lead = 0; }
    }
    if ((n - at) / unit < threads * 16) { unit = 1; lead = 0; }
    // The first piece starts at `at`; the others start on an edge.
    const std::size_t edge = at <= lead ? lead : lead + (at - lead + unit - 1) / unit * unit;
    const std::size_t units = n > edge ? (n - edge + unit - 1) / unit : 0;
    std::size_t p = threads * 64;
    if (p > units) p = units ? units : 1;
    pieces<Own, true>(p, h.threads, [&](std::size_t k) {
        const std::size_t a = k ? edge + units * k / p * unit : at, b = k + 1 < p ? edge + units * (k + 1) / p * unit : n;
        if (a < b) step(a, b);
    });
}

template <class F> struct Second;
template <class R, class C, class A, class B> struct Second<R (C::*)(A, B) const> { using type = std::remove_cvref_t<B>; };
template <class R, class C, class A, class B> struct Second<R (C::*)(A, B) const noexcept> { using type = std::remove_cvref_t<B>; };

} // namespace detail::parallel

// Threads a parallel call uses, the calling one included. Not to be called inside a task.
inline void set_parallel_threads(unsigned n) {
    if (detail::parallel::inside) rule_violation("set_parallel_threads inside a parallel task");
    detail::parallel::Workers::get().set(n);
}
inline unsigned parallel_threads() { return detail::parallel::Workers::get().threads(); }

// body(i, out[i]) for every i, on every core. The body writes its slot and what it makes itself; everything else is read-only, `out`
// included. Which thread runs an element, and when, is not fixed.
template <class T, class F>
void parallel_for(GrowBuf<T>& out, const F& body) {
    namespace p = detail::parallel;
    const std::size_t n = out.size();
    if (!n) return;
    T* const first = &out[0];
    std::size_t unit = 1, lead = 0;
    if (sizeof(T) < p::kLine) {
        const std::size_t at = reinterpret_cast<std::uintptr_t>(first) % p::kLine;
        if (p::kLine % sizeof(T) == 0 && at % sizeof(T) == 0) { unit = p::kLine / sizeof(T); lead = at ? (p::kLine - at) / sizeof(T) : 0; }
        else unit = p::kLine;                    // whole lines again after this many elements
    }
    p::spread<p::HeapOnly>(n, lead, unit, [&](std::size_t a, std::size_t b) { for (std::size_t i = a; i < b; ++i) body(i, first[i]); });
}

// body(0) + body(1) + ... + body(n - 1). Each block keeps its own total and the totals are added at the end, always in the same
// blocks and the same order: a sum of doubles is the same for any number of threads, but can differ in the last digits from a plain
// loop's. A sum of integers is exactly the loop's.
template <class F>
auto parallel_sum(std::size_t n, const F& body) {
    namespace p = detail::parallel;
    using R = std::remove_cvref_t<decltype(body(std::size_t(0)))>;
    static_assert(std::is_arithmetic_v<R>, "parallel_sum adds numbers");
    constexpr std::size_t kBlocks = 256;
    R part[kBlocks] = {};
    const std::size_t blocks = n < kBlocks ? n : kBlocks;
    p::spread<Scope>(blocks, 0, 1, [&](std::size_t a, std::size_t b) {
        for (std::size_t k = a; k < b; ++k) {
            R t = 0;
            for (std::size_t i = n / blocks * k + n % blocks * k / blocks, e = n / blocks * (k + 1) + n % blocks * (k + 1) / blocks; i < e; ++i) t = R(t + body(i));
            part[k] = t;
        }
    });
    R total = 0;
    for (std::size_t k = 0; k < blocks; ++k) total = R(total + part[k]);
    return total;
}

// The changes one block of requests asks for: change(j, value) asks for `apply(items[j], value)`.
template <class C>
class Changes {
public:
    void operator()(std::size_t item, const C& value) {
        if (item >= items_) [[unlikely]] rule_violation("update_all: a change to an item that isn't there");
        owners_[item >> shift_].push_back({std::uint32_t(item), value});
    }

private:
    struct Note { std::uint32_t item; C value; };
    std::size_t items_ = 0;
    unsigned shift_ = 0;
    using Lists = std::vector<std::vector<Note>>;
    Lists owners_;                              // kept between batches

    // One idle list per thread and change type. Swap it out while in use so
    // nested calls cannot see the outer batch. During thread teardown skip reuse.
    static Lists* idle() {
        static thread_local bool retired = false;
        if (retired) return nullptr;
        struct Cache {
            Lists lists;
            ~Cache() { retired = true; }
        };
        static thread_local Cache cache;
        return &cache.lists;
    }

    template<class T, class Ask, class Apply>
    static void small_batch(GrowBuf<T>& items, std::size_t n, const Ask& ask,
                            const Apply& apply, std::size_t batch) {
        Changes changes;
        changes.items_ = items.size();
        changes.shift_ = 31;                    // all valid indices select list zero
        auto* cached = idle();
        if (cached) changes.owners_.swap(*cached);
        changes.owners_.resize(1);
        auto& pending = changes.owners_[0];
        pending.reserve(32);
        T* const first = items.size() ? &items[0] : nullptr;
        struct Inside {
            bool was = detail::parallel::inside;
            Inside() { detail::parallel::inside = true; }
            ~Inside() { detail::parallel::inside = was; }
        } inside;
        for (std::size_t from = 0; from < n;) {
            const auto end = from + std::min(batch, n - from);
            { detail::parallel::HeapOnly own; for (; from < end; ++from) ask(from, changes); }
            {
                detail::parallel::HeapOnly own;
                for (const auto& c : pending) apply(first[c.item], c.value);
                pending.clear();
            }
        }
        // A request can emit many changes. Never retain an oversized spill.
        if (cached && cached->empty() && pending.capacity() <= 256)
            changes.owners_.swap(*cached);
    }
    template <class T, class A, class B> friend void update_all(GrowBuf<T>&, std::size_t, const A&, const B&, std::size_t);
    template <class T, class Ask, class Apply>
    static void general(GrowBuf<T>&, std::size_t, const Ask&, const Apply&, std::size_t);
};

template <class C>
template <class T, class Ask, class Apply>
void Changes<C>::general(GrowBuf<T>& items, std::size_t n, const Ask& ask, const Apply& apply, std::size_t batch) {
    namespace p = detail::parallel;
    const std::size_t size = items.size();
    if (!n) return;
    if (size > 0xffffffffu) rule_violation("update_all: more than 4294967295 items");
    if (!batch) batch = 1;
    p::Hold h;
    const unsigned threads = h.threads;
    // Owners are ranges of 2^shift items, 8 to 16 to a thread, so items that are popular together are likely to be spread. A small batch
    // has fewer: it would spend its time going from list to list.
    const bool large = batch / threads >= 16384;
    unsigned shift = 0;
    while (threads > 1 ? (size >> shift) > std::size_t(threads) * (large ? 16 : 4) : (size >> shift) > 1) ++shift;
    const std::size_t owners = (size >> shift) + 1;
    const std::size_t blocks = std::size_t(threads) * (large ? 4 : 2);
    std::vector<Changes<C>> notes(threads > 1 ? blocks + 1 : 1);
    for (auto& b : notes) { b.items_ = size; b.shift_ = shift; b.owners_.resize(owners); }
    T* const first = size ? &items[0] : nullptr;
    // Round 1 has counted what each owner gets. An owner with far more than its share is worked by several threads, each taking the items
    // of its own part: a part is chosen by the item's cache line, so an item still has one thread, and its changes stay in order. Every part
    // reads the whole list, so it pays only if a change costs more than reading past it. That is measured once, on the first long list.
    struct Task { std::size_t owner; unsigned part, parts; std::size_t count; };
    std::vector<Task> tasks;
    double cost = -1;                            // nanoseconds a change takes
    auto split = [&](std::size_t done) {
        std::size_t sum = 0;
        tasks.clear();
        for (std::size_t o = done; o < owners; ++o) {
            std::size_t c = 0;
            for (auto& b : notes) c += b.owners_[o].size();
            if (c) tasks.push_back({o, 0, 1, c});
            sum += c;
        }
        const std::size_t fair = sum / threads / 2 + 1;
        bool any = false;
        for (std::size_t i = 0, e = tasks.size(); i < e; ++i) {
            const Task t = tasks[i];
            if (t.count < 2048 || t.count < fair * 2) continue;
            if (cost < 0) {
                auto* l = &notes[0].owners_[t.owner];
                for (auto& b : notes) if (!b.owners_[t.owner].empty()) { l = &b.owners_[t.owner]; break; }
                // The best of eight samples: the first ones also pay for memory that isn't in the cache yet.
                std::size_t k = 0;
                const bool was = p::inside; p::inside = true;
                for (int sample = 0; sample < 8 && k < l->size(); ++sample) {
                    const std::size_t from = k, to = k + 32 < l->size() ? k + 32 : l->size();
                    const auto start = std::chrono::steady_clock::now();
                    { p::HeapOnly own; for (; k < to; ++k) apply(first[(*l)[k].item], (*l)[k].value); }
                    const double each = double(std::chrono::nanoseconds(std::chrono::steady_clock::now() - start).count()) / double(to - from);
                    if (cost < 0 || each < cost) cost = each;
                }
                p::inside = was;
                l->erase(l->begin(), l->begin() + std::ptrdiff_t(k));
            }
            if (cost < (threads < 4 ? 100 : 400.0 / threads)) return false;     // the more threads, the sooner it pays
            const std::size_t w = t.count / fair;
            const unsigned parts = w < threads ? unsigned(w) : threads;
            tasks[i].parts = parts; tasks[i].count /= parts;
            for (unsigned j = 1; j < parts; ++j) { Task u = tasks[i]; u.part = j; tasks.push_back(u); }
            any = true;
        }
        if (any) std::sort(tasks.begin(), tasks.end(), [](const Task& a, const Task& b) { return a.count > b.count; });
        return any;
    };
    auto applies_part = [&](const Task& t) {
        for (auto& b : notes) for (const auto& c : b.owners_[t.owner])
            if ((std::uint64_t(std::uint32_t(reinterpret_cast<std::uintptr_t>(first + c.item) / p::kLine) * 0x9e3779b1u) * t.parts) >> 32 == t.part) apply(first[c.item], c.value);
    };
    std::chrono::nanoseconds took;
    bool small = true;                           // the last batch was small enough for one thread, or it is time to try one again
    unsigned tries = 0;
    for (std::size_t from = 0; from < n;) {
        const std::size_t m = n - from < batch ? n - from : batch;
        auto asks = [&](std::size_t a, std::size_t b, Changes<C>& to) { for (std::size_t i = from + a; i < from + b; ++i) ask(i, to); };
        auto applies = [&](std::size_t o) { for (auto& b : notes) { for (const auto& c : b.owners_[o]) apply(first[c.item], c.value); b.owners_[o].clear(); } };
        if (threads == 1) {
            const bool was = p::inside; p::inside = true;
            { p::HeapOnly own; asks(0, m, notes[0]); }
            for (std::size_t o = 0; o < owners; ++o) { p::HeapOnly own; applies(o); }
            p::inside = was;
        } else {
            // This thread alone first, as in spread, unless the last batch was too much for it. What it asks for goes first, so the
            // changes stay in order.
            const auto start = std::chrono::steady_clock::now();
            std::size_t k = 1;
            const std::size_t at = !small ? 0 : p::alone<p::HeapOnly>(m, took, [&](std::size_t a) { const std::size_t b = k < m - a ? a + k : m; k *= 2; asks(a, b, notes[0]); return b; });
            if (at < m) p::pieces<p::HeapOnly>(blocks, threads, [&](std::size_t j) { asks(at + (m - at) * j / blocks, at + (m - at) * (j + 1) / blocks, notes[j + 1]); });
            const std::size_t done = !small ? 0 : p::alone<p::HeapOnly>(owners, took, [&](std::size_t o) { applies(o); return o + 1; });
            if (done < owners) {
                if (split(done)) {
                    p::pieces<p::HeapOnly>(tasks.size(), threads, [&](std::size_t k) { if (tasks[k].parts == 1) applies(tasks[k].owner); else applies_part(tasks[k]); });
                    for (const Task& t : tasks) if (t.parts > 1 && !t.part) for (auto& b : notes) b.owners_[t.owner].clear();
                } else p::pieces<p::HeapOnly>(owners - done, threads, [&](std::size_t o) { applies(done + o); });
            }
            small = std::chrono::steady_clock::now() - start < std::chrono::microseconds(TOPSTACK_PARALLEL_ALONE) || ++tries % 16 == 0;
        }
        from += m;
    }
}

// Changes shared items without locks, in two rounds per batch of requests. Round 1: ask(i, change) for each request, in parallel, with
// everything read-only. Round 2: apply(item, value) for each change, in parallel, every item with one owner at a time.
//
// Requests of a later batch see the changes, requests of the same batch don't. Changes to one item are applied in the order of the
// requests. Batches are cut by count, never by time, so the result is the same on every run and for any number of threads. `apply` must
// test again what `ask` tested if an earlier change can have made it untrue: two requests can both see the last $10.
template <class T, class Ask, class Apply>
void update_all(GrowBuf<T>& items, std::size_t n, const Ask& ask, const Apply& apply, std::size_t batch = 65536) {
    namespace p = detail::parallel;
    using C = typename p::Second<decltype(&Apply::operator())>::type;
    // Test once, outside the original algorithm. A nested call always runs locally.
    // A busy team can still fall back to one worker in general(), just as before.
    if constexpr (sizeof(typename Changes<C>::Note) <= 16 && std::is_trivially_copyable_v<C>) {
        if (n && std::min(n, batch) <= 256 && items.size() <= 0x80000000u &&
            (p::inside || parallel_threads() == 1))
            return Changes<C>::small_batch(items, n, ask, apply, batch ? batch : 1);
    }
    Changes<C>::general(items, n, ask, apply, batch);
}

} // namespace topstack
