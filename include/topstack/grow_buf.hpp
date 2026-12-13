#pragma once
#include <cstddef>
#include <topstack/stack.hpp>
#include <topstack/stack_set.hpp>

#include <cstdio>
#include <cstdlib>
#include <type_traits>

namespace topstack {

template <class T>
class GrowBuf {
public:
    explicit GrowBuf(Stack& s) {
        start_on(s);
        detail::link_if_catching(unwind_, this);
    }
    GrowBuf() : GrowBuf(default_set()) {}
    explicit GrowBuf(StackSet& set) : set_(&set), lent_(set.take()) {
        if (lent_ >= 0) {
            start_on(set.at(lent_));
        }
        detail::link_if_catching(unwind_, this);
    }


    ~GrowBuf() {
        detail::unlink_if_linked(unwind_);
        release();
    }

    GrowBuf(const GrowBuf&) = delete;
    GrowBuf& operator=(const GrowBuf&) = delete;

    GrowBuf(GrowBuf&& other) noexcept
        : stack_(other.stack_), mark_(other.mark_), data_(other.data_), state_(other.state_), set_(other.set_), lent_(other.lent_) {
        take_over_from(other);
        detail::link_if_catching(unwind_, this);
    }

    GrowBuf& operator=(GrowBuf&& other) noexcept {
        if (this != &other) {
            release();
            stack_ = other.stack_;
            mark_ = other.mark_;
            data_ = other.data_;
            state_ = other.state_;
            set_ = other.set_;
            lent_ = other.lent_;
            take_over_from(other);
        }
        return *this;
    }

    template <class... Args>
    T* push(Args&&... args) {
        if (!(sizeof(T) <= static_cast<std::size_t>(state_.cap - state_.end))) [[unlikely]] {
            if (!make_room(sizeof(T))) {
                return nullptr;
            }
        }
        T* obj = new (state_.end) T(std::forward<Args>(args)...);
        state_.end += sizeof(T);
        return obj;
    }

    T* extend(std::size_t n) requires std::is_trivially_default_constructible_v<T> {
        if (n > relay::max_data / sizeof(T)) {
            return nullptr;
        }
        std::size_t bytes = n * sizeof(T);
        if (!(bytes <= static_cast<std::size_t>(state_.cap - state_.end))) [[unlikely]] {
            if (!make_room(bytes)) {
                return nullptr;
            }
        }
        T* first = reinterpret_cast<T*>(state_.end);
        state_.end += bytes;
        return first;
    }

    void clear() {
        if constexpr (!std::is_trivially_destructible_v<T>) {
            for (T* p = end(); p != data_;) {
                (--p)->~T();
            }
        }
        char* start = reinterpret_cast<char*>(data_);
        if (stack_ && stack_->grower_ != &state_) {
            Stack& s = *stack_;
            s.reclaim_top();
            if (s.cur_ == state_.end) {
                s.rewind({static_cast<std::size_t>(start - s.base_), s.note_count(), &s});
            }
            state_.cap = start;
        }
        state_.end = start;
    }
    void truncate(std::size_t n) {
        if (n > size()) {
            rule_violation("GrowBuf::truncate to more elements than the buffer holds");
        }
        if constexpr (!std::is_trivially_destructible_v<T>) {
            for (T* p = end(); p != data_ + n;) {
                (--p)->~T();
            }
        }
        char* new_end = reinterpret_cast<char*>(data_ + n);
        if (stack_ && stack_->grower_ != &state_) {
            Stack& s = *stack_;
            s.reclaim_top();
            if (s.cur_ == state_.end) {
                s.rewind({static_cast<std::size_t>(new_end - s.base_), s.note_count(), &s});
            }
            state_.cap = new_end;
        }
        state_.end = new_end;
    }

    T& operator[](std::size_t i)             { return data_[i]; }
    const T& operator[](std::size_t i) const { return data_[i]; }
    std::size_t size() const                 { return static_cast<std::size_t>(end() - data_); }
    bool empty() const                       { return size() == 0; }
    T* data()                                { return data_; }
    T* begin()                               { return data_; }
    T* end()                                 { return reinterpret_cast<T*>(state_.end); }
    const T* begin() const                   { return data_; }
    const T* end() const                     { return reinterpret_cast<const T*>(state_.end); }

private:
    Stack* stack_ = nullptr;
    Stack::Mark mark_{};
    T* data_ = nullptr;
    Stack::GrowState state_{};
    StackSet* set_ = nullptr;
    int lent_ = -1;
    TOPSTACK_NO_UNIQUE_ADDRESS detail::Unwind unwind_;

    void acquire() {
        stack_->grower_ = &state_;
        stack_->lim_ = nullptr;
        state_.cap = stack_->base_ + stack_->usable();
    }

    TOPSTACK_SLOW_PATH bool make_room(std::size_t bytes) {
        if (!stack_) {
            assert(set_ && "push to a moved-from GrowBuf");
            return false;
        }
        if (reinterpret_cast<std::uintptr_t>(data_) % alignof(T) != 0) {
            return false;
        }
        Stack& s = *stack_;
        if (s.grower_ != &state_) {
            s.reclaim_top();
            char* top = s.cur_;
            if (top != state_.end) {
                rule_violation(top > state_.end
                    ? "push to a GrowBuf that is not on top of its stack: something was "
                      "allocated on the same stack after the buffer. Put things that are "
                      "allocated while the buffer grows on a different stack."
                    : "push to a GrowBuf after a rewind freed part of it");
            }
            acquire();
            if (bytes <= static_cast<std::size_t>(state_.cap - state_.end)) {
                return true;
            }
        }
        std::size_t offset = static_cast<std::size_t>(state_.end - s.base_);
        if (offset > s.limit_ || bytes > s.limit_ - offset || !s.advance(offset + bytes)) {
            return false;
        }
        state_.cap = s.base_ + s.usable();
        return true;
    }
    void release() {
        if (!stack_) {
            return;
        }
        Stack& s = *stack_;
        s.reclaim_top();
        std::size_t end_offset = static_cast<std::size_t>(state_.end - s.base_);
        if (s.top() < end_offset) {
            rule_violation("part of a GrowBuf was freed by a rewind while the buffer was still "
                           "alive (it grew after a mark that was later rewound)");
        }
        if constexpr (!std::is_trivially_destructible_v<T>) {
            for (T* p = end(); p != data_;) {
                (--p)->~T();
            }
        }
        if (s.top() == end_offset) {
            s.rewind(mark_);
        }
        if (lent_ >= 0) {
            set_->give_back(lent_);
        }
        stack_ = nullptr;
    }
    void take_over_from(GrowBuf& other) noexcept {
        if (stack_ && stack_->grower_ == &other.state_) {
            stack_->grower_ = &state_;
        }
        char* empty = reinterpret_cast<char*>(other.data_);
        other.stack_ = nullptr;
        other.state_ = {empty, empty};
        other.set_ = nullptr;
        other.lent_ = -1;
    }
    void start_on(Stack& s) {
        stack_ = &s;
        mark_ = s.mark();
        s.reclaim_top();
        AllocResult r = s.try_alloc(0, alignof(T));
        char* start = r.ptr ? static_cast<char*>(r.ptr) : s.cur_;
        data_ = reinterpret_cast<T*>(start);
        state_ = {start, start};
        if (r.ptr) {
            acquire();
        }
    }

};

} // namespace topstack
