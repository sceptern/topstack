#pragma once
#include <concepts>
#include <topstack/stack.hpp>

#include <cstddef>
#include <memory_resource>
#include <new>

namespace topstack {

class StackResource final : public std::pmr::memory_resource {
    public:
        StackResource() : StackResource(plain_stack()) {}
        explicit StackResource(Stack& s) : stack_(&s) {}
        StackResource(const StackResource&) = delete;
        StackResource& operator=(const StackResource&) = delete;
        Stack& stack() const { return *stack_; }
    private:
        void* do_allocate(std::size_t bytes, std::size_t align) override {
            void* p = stack_->alloc(bytes, align);
            if (!p) [[unlikely]] {
                throw std::bad_alloc();
            }
            return p;
        }

        void do_deallocate(void* p, std::size_t bytes, std::size_t) override {
            stack_->free_top(p, bytes);
        }
        bool do_is_equal(const std::pmr::memory_resource& other) const noexcept override {
            return this == &other;
        }
        Stack* stack_;
};



}
