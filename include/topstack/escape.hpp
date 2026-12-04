#pragma once
#include <topstack/stack.hpp>
#include <topstack/stack_set.hpp>

#include <cstddef>
#include <new>
#include <type_traits>
#include <utility>

namespace topstack {

namespace detail {
    template <class T> struct is_link8 : std::false_type {};
    template <class T, bool N> struct is_link8<BasicLink8<T, N>> : std::true_type {};
}

template <class T>
class Escape {
    static_assert(!detail::is_link8<std::remove_cv_t<T>>::value,
                      "a Link8 can't escape: it is set once, when its node is made. Use Ref or Ref16");
    static_assert(std::is_move_constructible_v<T>,
                      "an Escape's value must be movable (a Link8 member can't move: use Ref or Ref16)");
    public:
        template<class... Args>
        requires std::is_constructible_v<T, Args...>
        explicit(sizeof...(Args) != 1) Escape(Args&&... args) {
            Stack& s = plain_stack();
            Scope* scope = detail::innermost_scope;
            while (scope && &scope->stack_ != &s) {
                scope = scope->outer_;
            }
            void* mem = s.alloc(sizeof(T), alignof(T));
            if (!mem) {
                return;
            }
            ptr_ = new (mem) T(std::forward<Args>(args)...);
            if (!scope) {
                if constexpr (!std::is_trivially_destructible_v<T>) {
                    try {
                        s.add_cleanup(ptr_, destroy);
                    } catch (...) {
                        ptr_->~T();
                        throw;
                    }
                }
                result_ = ptr_;
                return;
            }
            std::size_t final = (scope->escapes_end_ + alignof(T) - 1) & ~(alignof(T) - 1);
            try {
                detail::escape_list().push_back({scope, static_cast<char*>(mem), sizeof(T), alignof(T), final,
                                                std::is_trivially_copyable_v<T> ? nullptr : move,
                                                std::is_trivially_destructible_v<T> ? nullptr : destroy});
            } catch (...) {
                ptr_->~T();
                throw;
            }
            ++detail::escape_count;
            scope->escapes_end_ = final + sizeof(T);
            result_ = reinterpret_cast<T*>(s.base_ + final);
        }
        T* get() const { return ptr_; }
        T& operator*() const { return *ptr_; }
        T* operator->() const { return ptr_; }
        T* result() const { return result_; }
    private:
        T* ptr_ = nullptr;
        T* result_ = nullptr;
        static void move(void* to, void* from) {
            T* f = static_cast<T*>(from);
            new (to) T(std::move(*f));
            f->~T();
        }
        static void destroy(void* p) { static_cast<T*>(p)->~T(); }
};

} // namespace topstack
