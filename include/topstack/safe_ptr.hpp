#pragma once
#include <cmath>
#include <topstack/stack.hpp>

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <new>
#include <type_traits>
#include <utility>
#include <vector>


namespace topstack {

namespace detail {

inline std::atomic<std::uint32_t>* gens = nullptr;

struct SlotShared {
    std::mutex lock;
    std::vector<std::uint32_t> free;
    Stack* table = nullptr;
};
inline SlotShared& slot_shared() {
    static SlotShared* s = new SlotShared;
    return *s;
}

struct SlotCache {
    static constexpr int size = 64;
    std::uint32_t slots[size];
    int n;
};
inline thread_local SlotCache slot_cache{};

TOPSTACK_SLOW_PATH inline void refill_slots() {
    SlotShared& s = slot_shared();
    std::lock_guard<std::mutex> hold(s.lock);
    SlotCache& c = slot_cache;
    while (c.n < SlotCache::size / 2 && !s.free.empty()) {
        c.slots[c.n++] = s.free.back();
        s.free.pop_back();
    }
    if (c.n > 0) {
        return;
    }
    if (!s.table) {
        auto [t, err] = Stack::create();
        if (!t) {
            std::fprintf(stderr, "topstack: the OS refused to reserve the SafePtr table\n");
            std::abort();
        }
        s.table = t.release();
        gens = static_cast<std::atomic<std::uint32_t>*>(const_cast<void*>(s.table->base()));
    }
    constexpr int batch = SlotCache::size / 2;
    void* mem = s.table->alloc(batch * sizeof(std::atomic<std::uint32_t>), alignof(std::atomic<std::uint32_t>));
     if (!mem) {
         std::fprintf(stderr, "topstack: more than 500 million Tracked objects at once\n");
         std::abort();
     }
     auto* first = static_cast<std::atomic<std::uint32_t>*>(mem);
     for (int i = 0; i < batch; i++) {
         new (first + i) std::atomic<std::uint32_t>(0);
     }
     std::uint32_t index = static_cast<std::uint32_t>(first - gens);
     for (int i = batch - 1; i >= 0; i--) {
         c.slots[c.n++] = index + static_cast<std::uint32_t>(i);
     }
}

TOPSTACK_SLOW_PATH inline void spill_slots() {
    SlotShared& s = slot_shared();
    std::lock_guard<std::mutex> hold(s.lock);
    SlotCache& c = slot_cache;
    try {
        while (c.n > SlotCache::size / 2) {
            s.free.push_back(c.slots[c.n - 1]);
            --c.n;
        }
    } catch (...) {}
}

inline std::uint32_t take_slot() {
    SlotCache& c = slot_cache;
    if (c.n == 0) [[unlikely]] {
        refill_slots();
    }
    return c.slots[--c.n];
}
inline constexpr std::uint32_t last_gen = 0xFFFFFFFFu;

inline void retire_slot(std::uint32_t slot) {
    std::uint32_t g = gens[slot].load(std::memory_order_relaxed) + 1;
    gens[slot].store(g, std::memory_order_relaxed);
    if (g == last_gen) [[unlikely]] {
        return;
    }
    SlotCache& c = slot_cache;
    if (c.n == SlotCache::size) [[unlikely]] {
        spill_slots();
    }
    if (c.n < SlotCache::size) {
        c.slots[c.n++] = slot;
    }
}

inline std::uint32_t renew_slot(std::uint32_t slot) {
    std::uint32_t g = gens[slot].load(std::memory_order_relaxed) + 1;
    if (g == last_gen) [[unlikely]] {
        std::uint32_t fresh = take_slot();
        gens[slot].store(g, std::memory_order_relaxed);
        return fresh;
    }
    gens[slot].store(g, std::memory_order_relaxed);
    return slot;
}

inline std::uint32_t gen_of(std::uint32_t slot) {
    return gens[slot].load(std::memory_order_relaxed);
}

} // namespace detail

template <class T> class SafePtr;

template <class T>
class Tracked {
    public:
        template <class... Args>
        requires std::is_constructible_v<T, Args...> && (sizeof...(Args) != 1 || !(std::is_same_v<std::remove_cvref_t<Args>, Tracked> && ...))
        explicit(sizeof...(Args) > 1) Tracked(Args&&... args)
            : value(std::forward<Args>(args)...), slot_(detail::take_slot()) {}

            Tracked(const Tracked& o) requires std::is_copy_constructible_v<T>
            : value(o.value), slot_(detail::take_slot()) {}
            Tracked(Tracked&& o) requires std::is_move_constructible_v<T>
            : value(std::move(o.value)), slot_(detail::take_slot()) {}

            Tracked& operator=(const Tracked& o) requires std::is_copy_assignable_v<T> {
                value = o.value;
                slot_ = detail::renew_slot(slot_);
                return *this;
            }
            Tracked& operator=(Tracked&& o) requires std::is_move_assignable_v<T> {
                value = std::move(o.value);
                slot_ = detail::renew_slot(slot_);
                return *this;
            }


            ~Tracked() { detail::retire_slot(slot_); }

            T value;
            T& operator*() { return value; }
            const T& operator*() const { return value; }
            T* operator->() { return &value; }
            const T* operator->() const { return &value; }

    private:
        std::uint32_t slot_;
        template <class> friend class SafePtr;

};

template <class T>
class SafePtr {
public:
    SafePtr() = default;
    SafePtr(std::nullptr_t) {}
    template <class U>
        requires std::is_convertible_v<U*, T*>
    SafePtr(Tracked<U>* t) {
        if (t) {
            ptr_ = &t->value;
            slot_ = t->slot_;
            gen_ = detail::gen_of(slot_);
        }
    }
    template <class U>
        requires std::is_convertible_v<U*, T*>
    SafePtr(Tracked<U>& t) : SafePtr(&t) {}
    template <class U>
        requires (std::is_convertible_v<U*, T*> && !std::is_same_v<U, T>)
    SafePtr(const SafePtr<U>& o) : ptr_(o.ptr_), slot_(o.slot_), gen_(o.gen_) {}

    T* get() const {
        if (ptr_ && detail::gen_of(slot_) != gen_) [[unlikely]] {
            destroyed();
        }
        return ptr_;
    }
    T& operator*() const { return *checked(); }
    T* operator->() const { return checked(); }

    bool alive() const { return ptr_ && detail::gen_of(slot_) == gen_; }
    explicit operator bool() const { return ptr_ != nullptr; }

    friend bool operator==(const SafePtr& a, const SafePtr& b) {
        return a.ptr_ == b.ptr_ && (!a.ptr_ || (a.slot_ == b.slot_ && a.gen_ == b.gen_));
    }
    friend bool operator==(const SafePtr& a, std::nullptr_t) { return !a.ptr_; }

private:
    T* ptr_ = nullptr;
    std::uint32_t slot_ = 0;
    std::uint32_t gen_ = 0;
    template <class> friend class SafePtr;

    T* checked() const {
        if (!ptr_) [[unlikely]] {
            rule_violation("a null SafePtr was used");
        }
        return get();
    }
    [[noreturn]] TOPSTACK_SLOW_PATH static void destroyed() {
        rule_violation("a SafePtr was used after its object was destroyed: its Scope or Scratch "
                       "ended, its stack was destroyed, a SlotPool freed it, or a new value was "
                       "assigned to it");
    }
};

} // namespace topstack
