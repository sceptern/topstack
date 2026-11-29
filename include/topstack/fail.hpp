#pragma once
#include <topstack/stack.hpp>

#ifdef TOPSTACK_NO_FAIL
#  error "topstack/fail.hpp: fail() and catch_from are turned off by TOPSTACK_NO_FAIL"
#else

#include <csetjmp>
#include <cstdint>
#if defined(_MSC_VER) && !defined(__clang__)
#  include <intrin.h>
#  define TOPSTACK_FRAME_ADDRESS() _AddressOfReturnAddress()
#else
#  define TOPSTACK_FRAME_ADDRESS() __builtin_frame_address(0)
#endif
#if defined(_MSC_VER) && !defined(__clang__)
#  define TOPSTACK_NOINLINE __declspec(noinline)
#else
#  define TOPSTACK_NOINLINE [[gnu::noinline]]
#endif
#include <functional>
#include <type_traits>
#include <utility>

namespace topstack {

namespace detail {
    struct CatchFrame {
        std::jmp_buf buf;
        CatchFrame* outer;
        const void* type;
        Stack::Mark mark;
        int depth;
        const void* top;
    };
    inline thread_local CatchFrame* catch_top = nullptr;
    template <class E> inline const char type_tag = 0;
    template <class E> inline thread_local E error_slot{};

    TOPSTACK_NOINLINE inline void unwind_to(const CatchFrame* target) {
        char here;
        const std::uintptr_t lo = reinterpret_cast<std::uintptr_t>(&here);
        const std::uintptr_t hi = reinterpret_cast<std::uintptr_t>(target->top);
        for (;;) {
            Unwind* u = unwind_top;
            while (u) {
                std::uintptr_t a = reinterpret_cast<std::uintptr_t>(u);
                if (a > lo && a < hi) {
                    break;
                }
                u = u->next;
            }
            if (!u) {
                return;
            }
            u->end(u->owner);
        }
    }
}

template <class T, class E>
struct Caught {
    T value;
    E error;
    bool failed;
};
template <class E>
struct Caught<void, E> {
    E error;
    bool failed;
};

template <class E>
[[noreturn]] void fail(E e) {
    static_assert(std::is_trivially_copyable_v<E>,
                  "fail(e): the error must be trivially copyable (a code, an enum, a struct "
                  "of numbers or string_views into data that outlives the catch_from)");
    detail::CatchFrame* f = detail::catch_top;
    while (f && f->type != &detail::type_tag<E>) {
        f = f->outer;
    }
    if (!f) {
        rule_violation("topstack::fail with no catch_from of that error type running on this thread");
    }
    detail::error_slot<E> = e;
    detail::unwind_to(f);
    detail::catch_top = f;
    detail::catching = f->depth;
    std::longjmp(f->buf, 1);
}

template <class E, class F, class... Args>
[[nodiscard]] TOPSTACK_NOINLINE auto catch_from(F&& f, Args&&... args) {
    using T = std::invoke_result_t<F&, Args&...>;
    static_assert(std::is_void_v<T> || std::is_default_constructible_v<T>,
                  "catch_from: the function's result must be default-constructible (it is "
                  "the value returned on failure)");
    detail::CatchFrame frame;
    frame.outer = detail::catch_top;
    frame.type = &detail::type_tag<E>;
    frame.mark = plain_stack().mark();
    frame.depth = detail::catching;
    frame.top = TOPSTACK_FRAME_ADDRESS();
    struct Restore {
        detail::CatchFrame* outer;
        int depth;
        ~Restore() {
            detail::catch_top = outer;
            detail::catching = depth;
        }
    } restore{frame.outer, frame.depth};
    detail::catch_top = &frame;
    ++detail::catching;
    if (setjmp(frame.buf) == 0) {
        if constexpr (std::is_void_v<T>) {
            std::invoke(f, args...);
            return Caught<T, E>{E{}, false};
        } else {
            T v = std::invoke(f, args...);
            return Caught<T, E>{std::move(v), E{}, false};
        }
    }
    detail::catch_top = frame.outer;
    detail::catching = frame.depth;
    plain_stack().rewind(frame.mark);
    if constexpr (std::is_void_v<T>) {
        return Caught<T, E>{detail::error_slot<E>, true};
    } else {
        return Caught<T, E>{T{}, detail::error_slot<E>, true};
    }
}

} // namespace topstack

#endif
