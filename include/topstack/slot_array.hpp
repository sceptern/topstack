#pragma once
#include "topstack/stack.hpp"
#include <fcntl.h>
#include <iterator>
#include <topstack/grow_buf.hpp>

#include <cstddef>
#include <cstdint>
#include <memory>
#include <type_traits>
#include <utility>

namespace topstack {

template <class T>
class SlotArray {
    static_assert(std::is_default_constructible_v<T>,
        "SlotArray<T> keeps a default-constructed T in every empty slot");

    public:
        SlotArray() : SlotArray(default_set()) {}
        explicit SlotArray(StackSet& set) : items_(set), marks_(set) {}

        SlotArray(const SlotArray&) = delete;
        SlotArray& operator=(const SlotArray&) = delete;

        bool resize(std::size_t n) {
            while (items_.size() < n) {
                if (!marks_.push(static_cast<unsigned char>(0))) {
                    return false;
                }
                if (!items_.push()) {
                    marks_.truncate(items_.size());
                    return false;
                }
            }
            return true;
        }

        void truncate(std::size_t n) {
            if (n >= items_.size()) {
                return;
            }
            for (std::size_t i = n; i < items_.size(); ++i) {
                if (marks_[i] != 0) {
                    --count_;
                }
            }
            items_.truncate(n);
            marks_.truncate(n);
        }

        std::size_t size() const { return items_.size(); }
        std::size_t count() const { return count_; }

        bool has(std::size_t i) const { return i < items_.size() && marks_[i] != 0; }
        T& get(std::size_t i) {
            if (!has(i)) [[unlikely]] {
                rule_violation("SlotArray::get: the slot is empty or out of range");
            }
            return items_[i];
        }
        const T& get(std::size_t i) const { return const_cast<SlotArray*>(this)->get(i); }

        template <class... Args>
        T& emplace(std::size_t i, Args&&... args) {
            if (i >= items_.size()) [[unlikely]] {
                rule_violation("SlotArray::emplace: index out of range");
            }
            if (marks_[i] != 0) [[unlikely]] {
                rule_violation("SlotArray::emplace: the slot is already full");
            }
            T* p = &items_[i];
            std::destroy_at(p);
            #if defined(__cpp_exceptions)
            try {
                std::construct_at(p, std::forward<Args>(args)...);
            } catch (...) {
                std::construct_at(p);
                throw;
            }
            #else
            std::construct_at(p, std::forward<Args>(args)...);
            #endif
            marks_[i] = 1;
            ++count_;
            return *p;
        }

        void erase(std::size_t i) {
            if (!has(i)) [[unlikely]] {
                rule_violation("SlotArray::erase: the slot is empty or out of range");
            }
            T* p = &items_[i];
            std::destroy_at(p);
            std::construct_at(p);
            marks_[i] = 0;
            --count_;
        }

        void clear() {
            for (std::size_t i = 0; i < items_.size(); ++i) {
                if (marks_[i] != 0) {
                    erase(i);
                }
            }
        }

        unsigned char mark(std::size_t i) const {
            if (i >= items_.size())[[unlikely]] {
                rule_violation("SlotArray::mark: index out of range");
            }
            return marks_[i];
        }

        void set_mark(std::size_t i, unsigned char m) {
            if (!has(i) || m == 0) [[unlikely]] {
                rule_violation("SlotArray::set_mark: the slot must be full and the mark nonzero");
            }
            marks_[i] = m;
        }
        const unsigned char* marks() const { return marks_.begin(); }
        template <class F>
        void for_each(F&& f) {
            const unsigned char* m = marks_.data();
            T* s = items_.data();
            const std::size_t n = items_.size();
            for (std::size_t i = 0; i < n; ++i) {
                if (m[i] != 0) {
                    f(i, s[i]);
                }
            }
        }

    private:
        GrowBuf<T> items_;
        GrowBuf<unsigned char> marks_;
        std::size_t count_ = 0;
};



} // namespace topstack
