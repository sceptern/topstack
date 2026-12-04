#pragma once
#include <topstack/stack.hpp>

#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <type_traits>
#include <utility>

namespace topstack {

namespace detail {

    struct ScratchState {
        Stack* stacks[2];
        int depth;
        int open[2];
    };
    inline thread_local ScratchState scratch{};

    struct ScratchOwner {
        std::unique_ptr<Stack> stacks[2];
        ~ScratchOwner() { scratch.stacks[0] = scratch.stacks[1] = nullptr; }
    };

    TOPSTACK_SLOW_PATH inline Stack& make_scratch_stack(int which) {
        static thread_local ScratchOwner owner;
        auto [s, err] = Stack::create();
        if (!s) {
            std::fprintf(stderr, "topstack: the OS refused to reserve this thread's scratch stack\n");
            std::abort();
        }
        owner.stacks[which] = std::move(s);
        scratch.stacks[which] = owner.stacks[which].get();
        return *scratch.stacks[which];
    }

    inline Stack& scratch_stack(int which) {
        Stack* s = scratch.stacks[which];
        if (s) [[likely]] {
            return *s;
        }
        return make_scratch_stack(which);
    }
}

class Scratch {
public:
    Scratch()
        : depth_(detail::scratch.depth + 1),
          stack_(detail::scratch_stack(depth_ & 1)),
          mark_(stack_.mark()),
          outer_open_(detail::scratch.open[depth_ & 1]) {
        detail::scratch.depth = depth_;
        detail::scratch.open[depth_ & 1] = depth_;
        detail::link_if_catching(unwind_, this);
    }
    ~Scratch() {
        detail::unlink_if_linked(unwind_);
        stack_.rewind(mark_);
        detail::scratch.open[depth_ & 1] = outer_open_;
        detail::scratch.depth = depth_ - 1;
    }
    Scratch(const Scratch&) = delete;
    Scratch& operator=(const Scratch&) = delete;

    // The same calls as a Stack's.
    template <class T, class... Args>
    [[nodiscard]] T* make(Args&&... args) {
        check();
        return stack_.make<T>(std::forward<Args>(args)...);
    }
    template <class T, class... Args>
    [[nodiscard]] MakeResult<T> try_make(Args&&... args) {
        check();
        return stack_.try_make<T>(std::forward<Args>(args)...);
    }
    [[nodiscard]] void* alloc(std::size_t bytes, std::size_t align = alignof(std::max_align_t)) {
        check();
        return stack_.alloc(bytes, align);
    }
    [[nodiscard]] AllocResult try_alloc(std::size_t bytes, std::size_t align = alignof(std::max_align_t)) {
        check();
        return stack_.try_alloc(bytes, align);
    }
    template <class T>
    requires std::is_trivially_destructible_v<T>
    [[nodiscard]] T* make_array(std::size_t n) {
        check();
        return stack_.make_array<T>(n);
    }
    template <class T>
    requires std::is_trivially_destructible_v<T>
    [[nodiscard]] MakeResult<T> try_make_array(std::size_t n) {
        check();
        return stack_.try_make_array<T>(n);
    }


    Stack& stack() const { return stack_; }

private:
    int depth_;
    Stack& stack_;
    Stack::Mark mark_;
    int outer_open_;
    TOPSTACK_NO_UNIQUE_ADDRESS detail::Unwind unwind_;

    void check() const {
#ifndef NDEBUG
        if (detail::scratch.open[depth_ & 1] != depth_) [[unlikely]] {
            rule_violation("a Scratch was used while a newer Scratch on the same stack is open, "
                           "which would free what it makes. Make results with plain make, or "
                           "use the innermost Scratch");
        }
#endif
    }
};

} // namespace topstack
