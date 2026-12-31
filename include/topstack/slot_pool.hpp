#pragma once
#include <topstack/grow_buf.hpp>

#include <bit>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <type_traits>
#include <utility>

#ifndef TOPSTACK_POOL_CHECKS
#  ifdef NDEBUG
#    define TOPSTACK_POOL_CHECKS 0
#  else
#    define TOPSTACK_POOL_CHECKS 1
#  endif
#endif

namespace topstack {

template <class T>
class SlotPool {
    static_assert(std::is_default_constructible_v<T> && std::is_move_assignable_v<T>,
                  "SlotPool<T> needs T{} (what a freed slot holds) and move assignment "
                  "(how a slot is reused)");

public:
    SlotPool() : SlotPool(default_set()) {}
    explicit SlotPool(StackSet& set)
        : items_(set), free_(set)
        #if TOPSTACK_POOL_CHECKS
        , freed_(set)
        #endif
        {}

    SlotPool(const SlotPool&) = delete;
    SlotPool& operator=(const SlotPool&) = delete;
    SlotPool(SlotPool&& other) noexcept
        : items_(std::move(other.items_)), free_(std::move(other.free_)),
        #if TOPSTACK_POOL_CHECKS
          freed_(std::move(other.freed_)),
          #endif
          free_top_(std::exchange(other.free_top_, other.free_.data())) {}
    SlotPool& operator=(SlotPool&& other) noexcept {
        items_ = std::move(other.items_);
        free_ = std::move(other.free_);
        #if TOPSTACK_POOL_CHECKS
        freed_ = std::move(other.freed_);
        #endif
        free_top_ = std::exchange(other.free_top_, other.free_.data());
        return *this;
    }

    template <class... Args>
    T* make(Args&&... args) {
        if (free_top_ != free_.data()) {
            std::uint32_t i = free_top_[-1];
            // Every recorded index was checked by free_index; checked again (one compare on
            // the reuse path) so a slot is never written outside the pool, as in Goose.
            if (i >= items_.size()) {
                rule_violation("SlotPool: a recycled index outside the pool");
            }
            items_[i] = T(std::forward<Args>(args)...);
            --free_top_;
            #if TOPSTACK_POOL_CHECKS
            set_freed(i, false);
            #endif
            return &items_[i];
        }
        if (items_.size() >= max_slots) {
            return nullptr;
        }
        #if TOPSTACK_POOL_CHECKS
        if (items_.size() % 64 == 0 && !freed_.push(std::uint64_t(0))) {
            return nullptr;
        }
        #endif
        return items_.push(std::forward<Args>(args)...);
    }

    // make, returning the slot's number (as Goose's alloc_index), or -1 if out of memory.
    template <class... Args>
    std::size_t make_index(Args&&... args) {
        T* p = make(std::forward<Args>(args)...);
        return p ? static_cast<std::size_t>(p - items_.data()) : std::size_t(-1);
    }

    void free(T* p) { free_checked(index_of(p)); }     // index_of has checked it

    void free_index(std::size_t i) {
        // In every build, as Goose's slot_pool free(i): a wrong index would otherwise be
        // handed out again by make and written outside the pool.
        if (i >= items_.size()) {
            rule_violation("SlotPool::free_index: not a slot of this pool");
        }
        free_checked(i);
    }

    void recycle_all() {
        free_top_ = free_.data();
        for (std::size_t i = items_.size(); i > 0;) {
            --i;
            if constexpr (!std::is_trivially_destructible_v<T>) {
                items_[i] = T{};
            }
            push_free(i);
        }
        #if TOPSTACK_POOL_CHECKS
        for (std::uint64_t& w : freed_) {
            w = ~std::uint64_t(0);
        }
        #endif
    }

    std::size_t index_of(const T* p) const {
        std::uintptr_t a = reinterpret_cast<std::uintptr_t>(p);
        std::uintptr_t first = reinterpret_cast<std::uintptr_t>(items_.begin());
        std::uintptr_t last = reinterpret_cast<std::uintptr_t>(items_.end());
        // offset / sizeof(T) and whether it divides evenly, with one multiply: times the inverse
        // of sizeof(T)'s odd part modulo 2^64, a multiple gives the quotient (once its low
        // bits, all 0, are rotated away) and anything else a number too large to be one.
        constexpr unsigned twos = static_cast<unsigned>(std::countr_zero(sizeof(T)));
        const std::uint64_t offset = a - first;
        const std::uint64_t i = std::rotr(offset * inverse(sizeof(T) >> twos), static_cast<int>(twos));
        if (offset >= last - first || i > ~std::uint64_t(0) / sizeof(T)) [[unlikely]] {   // (a < first wraps around)
            rule_violation("SlotPool: the pointer is not to a slot of this pool");
        }
        return static_cast<std::size_t>(i);
    }

    T& operator[](std::size_t i)             { return items_[i]; }
    const T& operator[](std::size_t i) const { return items_[i]; }

    std::size_t slots() const { return items_.size(); }
    std::size_t live() const  { return items_.size() - free_count(); }

private:
    static constexpr std::size_t max_slots = std::uint32_t(-1);

    GrowBuf<T> items_;
    GrowBuf<std::uint32_t> free_;
    #if TOPSTACK_POOL_CHECKS
    GrowBuf<std::uint64_t> freed_;
    #endif
    std::uint32_t* free_top_ = free_.data();

    void free_checked(std::size_t i) {
        #if TOPSTACK_POOL_CHECKS
        if (is_freed(i)) {
            rule_violation("SlotPool: a slot was freed twice");
        }
        #endif
        if constexpr (!std::is_trivially_destructible_v<T>) {
            T* p = &items_[i];
            std::destroy_at(p);
            std::construct_at(p);
        }
        push_free(i);
        #if TOPSTACK_POOL_CHECKS
        set_freed(i, true);
        #endif
    }
    static constexpr std::uint64_t inverse(std::uint64_t odd) {
        std::uint64_t x = odd;                              // right in 3 bits, and each round doubles them
        for (int k = 0; k < 5; ++k) x *= 2 - odd * x;
        return x;
    }
    std::size_t free_count() const {
        return static_cast<std::size_t>(free_top_ - free_.begin());
    }
    void push_free(std::size_t i) {
        if (free_top_ != free_.end()) {
            *free_top_++ = static_cast<std::uint32_t>(i);
        } else if (free_.push(static_cast<std::uint32_t>(i))) {
            free_top_ = free_.data() + free_.size();
        } else {
            rule_violation("SlotPool: no room left for its list of free slots");
        }
    }
    #if TOPSTACK_POOL_CHECKS

    bool is_freed(std::size_t i) const { return freed_[i / 64] >> (i % 64) & 1; }
    void set_freed(std::size_t i, bool on) {
        std::uint64_t bit = std::uint64_t(1) << (i % 64);
        if (on) freed_[i / 64] |= bit;
        else    freed_[i / 64] &= ~bit;
    }
    #endif
};

} // namespace topstack
