#pragma once
// Records of different kinds stored back to back, each at its own size, like Goose's
// variable-mode enums:
//
//   struct Tick {};
//   struct Move { int32_t id; int16_t dx, dy; };
//   struct Say  { int32_t id; topstack::Text<uint8_t> text; };
//
//   topstack::RecordBuf<Tick, Move, Say> log;      // its own stack, grows in place
//   log.push(Move{7, 1, -1});                       // 1 + 8 bytes
//   log.push(Say{7, "hello"});                      // 1 + 4 + 1 + 5 bytes
//   log.for_each(topstack::overload{
//       [](const Tick&) {},
//       [](const Move& m) { ... m.dx ... },
//       [](const Say& s) { ... s.text.size() ... },
//   });
//
// A kind is a plain struct (an aggregate: no constructors, no base classes, no C
// arrays; std::array is fine) of up to 32 fields. Each field is trivially copyable,
// or a Text or an Array: a run of chars or of elements whose length is stored as the
// given unsigned type. A record is a one-byte tag (the kind's position in the list)
// and then the fields in declaration order, each as its bytes, with no padding between
// them; a Text or Array is its length and then its elements. Records are read as
// copies: the library finds a struct's fields itself (the way Boost.PFR does, by
// counting them with brace initialization and reaching them with structured bindings),
// copies them out for each handler, and points Texts and Arrays at their elements in
// the buffer.
//
// Records can't be indexed, only walked, since each one's position depends on the
// sizes before it. A record's offset (bytes() before pushing it) can be kept and read
// back with read_at. mark() and truncate() drop every record pushed after a mark.
#include <topstack/grow_buf.hpp>

#include <cassert>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <initializer_list>
#include <iterator>
#include <limits>
#include <string_view>
#include <tuple>
#include <type_traits>
#include <utility>

namespace topstack {

// Handlers for for_each and edit, one lambda per kind: overload{[](const A&) {}, ...}.
template <class... F> struct overload : F... { using F::operator()...; };
template <class... F> overload(F...) -> overload<F...>;

// Asks push for room for n elements in a Text or Array, to be filled afterwards.
struct Room { std::size_t n; };
inline constexpr Room room(std::size_t n) { return {n}; }

template <class... Ks> class RecordBuf;

namespace detail {
    // Converts to anything: used to count a struct's fields.
    struct any_field {
        template <class U> constexpr operator U() const noexcept;
    };
    template <class S>
    inline constexpr bool not_any_field = !std::is_same_v<std::remove_cvref_t<S>, any_field>;
    struct seq_access;
}

// A run of chars inside a record, its length stored as a Len. In a struct you push,
// it is the text to copy in (or room(n)); in a record read back, it refers to the
// chars inside the buffer, which can be changed in place.
template <class Len = std::uint32_t>
class Text {
    static_assert(std::is_unsigned_v<Len>, "a Text's length type must be an unsigned integer");
public:
    using value_type = char;
    using length_type = Len;

    constexpr Text() = default;
    template <class S>
        requires detail::not_any_field<S> && std::is_convertible_v<const S&, std::string_view>
    Text(const S& s) {
        std::string_view v = s;
        p_ = const_cast<char*>(v.data());
        n_ = v.size();
    }
    constexpr Text(Room r) : n_(r.n), room_(true) {}

    std::size_t size() const { return n_; }
    bool empty() const { return n_ == 0; }
    char* data() const { return p_; }
    char& operator[](std::size_t i) const { return p_[i]; }
    char* begin() const { return p_; }
    char* end() const { return p_ + n_; }
    std::string_view view() const { return {p_, n_}; }
    operator std::string_view() const { return {p_, n_}; }

private:
    friend struct detail::seq_access;
    char* p_ = nullptr;
    std::size_t n_ = 0;
    bool room_ = false;
};

// A run of trivially copyable elements inside a record, its length stored as a Len.
// The elements sit unaligned in the buffer, so they are read and written as copies:
// a[i] returns one, a.set(i, v) stores one.
template <class T, class Len = std::uint32_t>
class Array {
    static_assert(std::is_unsigned_v<Len>, "an Array's length type must be an unsigned integer");
    static_assert(std::is_trivially_copyable_v<T>, "an Array's elements must be trivially copyable");
public:
    using value_type = T;
    using length_type = Len;

    constexpr Array() = default;
    Array(std::initializer_list<T> l) : p_(bytes_of(l.begin())), n_(l.size()) {}
    template <class R>
        requires detail::not_any_field<R> && requires(const R& r) {
            { std::data(r) } -> std::convertible_to<const T*>;
            { std::size(r) } -> std::convertible_to<std::size_t>;
        }
    Array(const R& r) : p_(bytes_of(std::data(r))), n_(std::size(r)) {}
    constexpr Array(Room r) : n_(r.n), room_(true) {}

    std::size_t size() const { return n_; }
    bool empty() const { return n_ == 0; }
    T operator[](std::size_t i) const {
        T v;
        std::memcpy(&v, p_ + i * sizeof(T), sizeof(T));
        return v;
    }
    void set(std::size_t i, const T& v) const { std::memcpy(p_ + i * sizeof(T), &v, sizeof(T)); }

    class iterator {
    public:
        using iterator_category = std::input_iterator_tag;
        using value_type = T;
        using difference_type = std::ptrdiff_t;
        using pointer = void;
        using reference = T;
        iterator() = default;
        explicit iterator(const char* p) : p_(p) {}
        T operator*() const { T v; std::memcpy(&v, p_, sizeof(T)); return v; }
        iterator& operator++() { p_ += sizeof(T); return *this; }
        iterator operator++(int) { iterator old = *this; p_ += sizeof(T); return old; }
        bool operator==(const iterator&) const = default;
    private:
        const char* p_ = nullptr;
    };
    iterator begin() const { return iterator(p_); }
    iterator end() const { return iterator(p_ + n_ * sizeof(T)); }

private:
    friend struct detail::seq_access;
    static char* bytes_of(const T* p) { return const_cast<char*>(reinterpret_cast<const char*>(p)); }
    char* p_ = nullptr;
    std::size_t n_ = 0;
    bool room_ = false;
};

namespace detail {
    template <class F> struct seq_traits { static constexpr bool is_seq = false; };
    template <class L> struct seq_traits<Text<L>> {
        static constexpr bool is_seq = true;
        using elem = char;
        using len = L;
    };
    template <class E, class L> struct seq_traits<Array<E, L>> {
        static constexpr bool is_seq = true;
        using elem = E;
        using len = L;
    };
    template <class F> inline constexpr bool is_seq_v = seq_traits<std::remove_cvref_t<F>>::is_seq;

    struct seq_access {
        template <class S> static char*& p(S& s) { return s.p_; }
        template <class S> static std::size_t& n(S& s) { return s.n_; }
        template <class S> static bool& room(S& s) { return s.room_; }
        template <class S> static std::size_t n(const S& s) { return s.n_; }
    };

    //finding a struct's fields

    inline constexpr std::size_t max_fields = 32;

    template <class T, std::size_t... I>
    constexpr bool init_with(std::index_sequence<I...>) {
        return requires { T{(void(I), any_field{})...}; };
    }
    template <class T, std::size_t N = max_fields>
    constexpr std::size_t count_fields() {
        if constexpr (N == 0) {
            return 0;
        } else if constexpr (init_with<T>(std::make_index_sequence<N>{})) {
            return N;
        } else {
            return count_fields<T, N - 1>();
        }
    }

    // The fields of a plain struct with N fields, as a tuple of references (generated).
    template <std::size_t N, class T>
    constexpr auto tie_fields(T& t) {
        if constexpr (N == 0) {
            (void)t;
            return std::tuple<>{};
        } else if constexpr (N == 1) {
            auto& [f0] = t;
            return std::tie(f0);
        } else if constexpr (N == 2) {
            auto& [f0, f1] = t;
            return std::tie(f0, f1);
        } else if constexpr (N == 3) {
            auto& [f0, f1, f2] = t;
            return std::tie(f0, f1, f2);
        } else if constexpr (N == 4) {
            auto& [f0, f1, f2, f3] = t;
            return std::tie(f0, f1, f2, f3);
        } else if constexpr (N == 5) {
            auto& [f0, f1, f2, f3, f4] = t;
            return std::tie(f0, f1, f2, f3, f4);
        } else if constexpr (N == 6) {
            auto& [f0, f1, f2, f3, f4, f5] = t;
            return std::tie(f0, f1, f2, f3, f4, f5);
        } else if constexpr (N == 7) {
            auto& [f0, f1, f2, f3, f4, f5, f6] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6);
        } else if constexpr (N == 8) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7);
        } else if constexpr (N == 9) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8);
        } else if constexpr (N == 10) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9);
        } else if constexpr (N == 11) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10);
        } else if constexpr (N == 12) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11);
        } else if constexpr (N == 13) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12);
        } else if constexpr (N == 14) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13);
        } else if constexpr (N == 15) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14);
        } else if constexpr (N == 16) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15);
        } else if constexpr (N == 17) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16);
        } else if constexpr (N == 18) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17);
        } else if constexpr (N == 19) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18);
        } else if constexpr (N == 20) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19);
        } else if constexpr (N == 21) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20);
        } else if constexpr (N == 22) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21);
        } else if constexpr (N == 23) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22);
        } else if constexpr (N == 24) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23);
        } else if constexpr (N == 25) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24);
        } else if constexpr (N == 26) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25);
        } else if constexpr (N == 27) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25, f26] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25, f26);
        } else if constexpr (N == 28) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25, f26, f27] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25, f26, f27);
        } else if constexpr (N == 29) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25, f26, f27, f28] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25, f26, f27, f28);
        } else if constexpr (N == 30) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25, f26, f27, f28, f29] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25, f26, f27, f28, f29);
        } else if constexpr (N == 31) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25, f26, f27, f28, f29, f30] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25, f26, f27, f28, f29, f30);
        } else if constexpr (N == 32) {
            auto& [f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25, f26, f27, f28, f29, f30, f31] = t;
            return std::tie(f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25, f26, f27, f28, f29, f30, f31);
        }
    }
    template <class F> constexpr std::size_t fixed_size_of() {
        if constexpr (seq_traits<F>::is_seq) {
            return sizeof(typename seq_traits<F>::len);
        } else {
            static_assert(std::is_trivially_copyable_v<F>,
                          "a record's fields must be trivially copyable, or a Text or Array "
                          "(a std::string or a Ref can't be a record field)");
            return sizeof(F);
        }
    }

    // Writing and reading one kind's fields.
    template <class T>
    struct record_io {
        static_assert(std::is_aggregate_v<T>,
                      "a record kind must be a plain struct (no constructors, no base classes)");
        static_assert(!init_with<T>(std::make_index_sequence<max_fields + 1>{}),
                      "a record kind can have at most 32 fields");
        static constexpr std::size_t N = count_fields<T>();
        using Tie = decltype(tie_fields<N>(std::declval<T&>()));
        template <std::size_t I> using field = std::remove_cvref_t<std::tuple_element_t<I, Tie>>;

        static constexpr std::size_t fixed = []<std::size_t... I>(std::index_sequence<I...>) {
            return (std::size_t(0) + ... + fixed_size_of<field<I>>());
        }(std::make_index_sequence<N>{});
        static constexpr bool has_seq = []<std::size_t... I>(std::index_sequence<I...>) {
            return (false || ... || is_seq_v<field<I>>);
        }(std::make_index_sequence<N>{});
        // The last Text or Array: the one open() grows.
        static constexpr std::size_t last_seq = []<std::size_t... I>(std::index_sequence<I...>) {
            std::size_t last = N;
            ((is_seq_v<field<I>> ? (last = I) : 0), ...);
            return last;
        }(std::make_index_sequence<N>{});

        template <std::size_t... I, class Fn>
        static void each(T& v, std::index_sequence<I...>, Fn&& fn) {
            auto t = tie_fields<N>(v);
            (void)t;
            (fn(std::get<I>(t)), ...);
        }
        template <std::size_t From, std::size_t To, class Fn>
        static void each_in(T& v, Fn&& fn) {
            [&]<std::size_t... I>(std::index_sequence<I...>) {
                each(v, std::index_sequence<(From + I)...>{}, fn);
            }(std::make_index_sequence<To - From>{});
        }

        // The bytes v takes in a record, without the tag.
        static std::size_t size_of(T& v) {
            if constexpr (!has_seq) {
                return fixed;
            } else {
                std::size_t n = fixed;
                each_in<0, N>(v, [&](auto& f) {
                    using F = std::remove_cvref_t<decltype(f)>;
                    if constexpr (is_seq_v<F>) {
                        n += seq_access::n(f) * sizeof(typename seq_traits<F>::elem);
                    }
                });
                return n;
            }
        }

        // Writes fields [From, To) of v at p and returns the end. Texts and Arrays are
        // copied in (or left as room) and pointed at their elements in the buffer.
        template <std::size_t From = 0, std::size_t To = N>
        static char* write(char* p, T& v) {
            each_in<From, To>(v, [&](auto& f) { p = write_field(p, f); });
            return p;
        }
        template <class F> static char* write_field(char* p, F& f) {
            if constexpr (is_seq_v<F>) {
                using Len = typename seq_traits<F>::len;
                std::size_t n = seq_access::n(f);
                store_len<Len>(p, n);
                p += sizeof(Len);
                std::size_t bytes = n * sizeof(typename seq_traits<F>::elem);
                if (!seq_access::room(f) && bytes) {
                    std::memcpy(p, seq_access::p(f), bytes);
                }
                seq_access::p(f) = p;
                seq_access::room(f) = false;
                return p + bytes;
            } else {
                std::memcpy(p, &f, sizeof f);
                return p + sizeof f;
            }
        }
        template <class Len> static void store_len(char* p, std::size_t n) {
            if (n > std::numeric_limits<Len>::max()) [[unlikely]] {
                rule_violation("a record's Text or Array is longer than its length type can hold");
            }
            Len len = static_cast<Len>(n);
            std::memcpy(p, &len, sizeof len);
        }

        // Writes v's fixed fields back over the record at p (lengths can't change).
        static void write_back(char* p, T& v) {
            each_in<0, N>(v, [&](auto& f) {
                using F = std::remove_cvref_t<decltype(f)>;
                if constexpr (is_seq_v<F>) {
                    p += sizeof(typename seq_traits<F>::len) +
                         seq_access::n(f) * sizeof(typename seq_traits<F>::elem);
                } else {
                    std::memcpy(p, &f, sizeof f);
                    p += sizeof f;
                }
            });
        }

        // Reads the record at p into v and returns the end.
        static const char* read(const char* p, T& v) {
            each_in<0, N>(v, [&](auto& f) {
                using F = std::remove_cvref_t<decltype(f)>;
                if constexpr (is_seq_v<F>) {
                    using Len = typename seq_traits<F>::len;
                    Len len;
                    std::memcpy(&len, p, sizeof len);
                    p += sizeof len;
                    seq_access::p(f) = const_cast<char*>(p);
                    seq_access::n(f) = len;
                    p += std::size_t(len) * sizeof(typename seq_traits<F>::elem);
                } else {
                    std::memcpy(&f, p, sizeof f);
                    p += sizeof f;
                }
            });
            return p;
        }

        // The end of the record at p, reading only the lengths.
        static const char* skip(const char* p) {
            if constexpr (!has_seq) {
                return p + fixed;
            } else {
                T v{};
                return read(p, v);
            }
        }
    };

    template <class T, class... Ks> constexpr std::size_t count_of() {
        return (std::size_t(0) + ... + std::size_t(std::is_same_v<T, Ks>));
    }
    template <class T, class... Ks> constexpr std::size_t index_of() {
        std::size_t i = 0, found = sizeof...(Ks);
        ((std::is_same_v<T, Ks> && found == sizeof...(Ks) ? (found = i) : 0, ++i), ...);
        return found;
    }
    template <std::size_t I, class... Ks> using kind_at = std::tuple_element_t<I, std::tuple<Ks...>>;
}

// Records of the kinds Ks..., back to back in a GrowBuf on its own stack (by default
// one from the thread's StackSet, like any GrowBuf). Freed when the RecordBuf is.
template <class... Ks>
class RecordBuf {
    static constexpr std::size_t K = sizeof...(Ks);
    static_assert(K >= 1 && K <= 256, "a RecordBuf holds 1 to 256 kinds");
    static_assert(((detail::count_of<Ks, Ks...>() == 1) && ...), "a RecordBuf lists each kind once");

public:
    // A position between records, from mark(); truncate(mark) drops what came after.
    class Mark {
        friend class RecordBuf;
        std::size_t at_ = 0;
        std::size_t epoch_ = 0;
        const RecordBuf* owner_ = nullptr;
    };

    // Writes the record that grows last, until close() (or the end of its scope).
    template <class T> class Open;

    RecordBuf() = default;
    explicit RecordBuf(StackSet& set) : buf_(set) {}
    explicit RecordBuf(Stack& s) : buf_(s) {}
    RecordBuf(const RecordBuf&) = delete;
    RecordBuf& operator=(const RecordBuf&) = delete;

    // Appends a record and returns it as read back: its Texts and Arrays refer to their
    // elements in the buffer (room(n) ones are there to be filled).
    template <class T> T push(T v) {
        constexpr std::size_t tag = detail::index_of<T, Ks...>();
        static_assert(tag < K, "push: this kind isn't one of the RecordBuf's kinds");
        assert(!open_ && "push while a record is still open");
        using io = detail::record_io<T>;
        std::size_t n = 1 + io::size_of(v);
        char* p = reinterpret_cast<char*>(buf_.extend(n));
        if (!p) [[unlikely]] {
            rule_violation("a RecordBuf ran out of memory (its stack's reservation is full)");
        }
        *p = static_cast<char>(tag);
        io::write(p + 1, v);
        return v;
    }

    // Starts a record whose last Text or Array grows with append() until close(); the
    // record is the top of its stack, so it grows in place. v gives the other fields
    // (and what the growing one starts with). Nothing else may be pushed meanwhile.
    template <class T> Open<T> open(T v) { return Open<T>(*this, v); }

    // Calls f with each record, oldest first, as a const T&. f must take every kind:
    // overload{...} with one lambda per kind, or a catch-all [](const auto&) {}.
    template <class F> void for_each(F&& f) const {
        static_assert((std::is_invocable_v<F&, const Ks&> && ...),
                      "for_each: the handlers don't take every kind (add [](const auto&) {} "
                      "to skip the rest)");
        check_not_open("for_each");
        const char* p = data();
        const char* end = p + buf_.size();
        while (p < end) {
            p = dispatch<false>(p, f);
        }
    }

    // Like for_each, but f takes each record as a T&, and its fields are written back
    // afterwards. A Text's or Array's elements can be changed, not its length.
    template <class F> void edit(F&& f) {
        static_assert((std::is_invocable_v<F&, Ks&> && ...),
                      "edit: the handlers don't take every kind (add [](const auto&) {} "
                      "to skip the rest)");
        check_not_open("edit");
        const char* p = data();
        const char* end = p + buf_.size();
        while (p < end) {
            p = dispatch<true>(p, f);
        }
    }

    // Calls f with the one record that starts at offset (bytes() before it was pushed).
    template <class F> void read_at(std::size_t offset, F&& f) const {
        static_assert((std::is_invocable_v<F&, const Ks&> && ...),
                      "read_at: the handlers don't take every kind (add [](const auto&) {} "
                      "to skip the rest)");
        if (offset >= buf_.size()) [[unlikely]] {
            rule_violation("RecordBuf::read_at past the last record");
        }
        dispatch<false>(data() + offset, f);
    }

    std::size_t bytes() const { return buf_.size(); }
    bool empty() const { return buf_.empty(); }

    Mark mark() const {
        check_not_open("mark");
        Mark m;
        m.at_ = buf_.size();
        m.epoch_ = epoch_;
        m.owner_ = this;
        return m;
    }
    // Drops every record pushed after m; those before it stay. The memory is kept for
    // the next pushes.
    void truncate(Mark m) {
        check_not_open("truncate");
        assert(m.owner_ == this && "truncate with another RecordBuf's mark");
        if (m.at_ > buf_.size()) [[unlikely]] {
            rule_violation("RecordBuf::truncate to a mark past the end (a mark taken after "
                           "an earlier truncate or clear to before it)");
        }
        // A mark is the end of the buffer when taken; with no truncate since, it is
        // still a record boundary. Otherwise (debug builds) check it is one.
        assert((m.epoch_ == epoch_ || is_boundary(m.at_)) &&
               "truncate to a mark that is no longer between two records (an earlier "
               "truncate or clear went back past it)");
        buf_.truncate(m.at_);
        ++epoch_;
    }
    void clear() {
        check_not_open("clear");
        buf_.clear();
        ++epoch_;
    }

private:
    GrowBuf<unsigned char> buf_;
    std::size_t epoch_ = 0;
    bool open_ = false;

    const char* data() const { return reinterpret_cast<const char*>(buf_.begin()); }
    char* data_mut() { return reinterpret_cast<char*>(buf_.begin()); }

    void check_not_open(const char* what) const {
        if (open_) [[unlikely]] {
            open_violation(what);
        }
    }
    [[noreturn]] TOPSTACK_SLOW_PATH static void open_violation(const char* what) {
        (void)what;
        rule_violation("a RecordBuf was used (for_each, edit, mark, truncate or clear) while "
                       "a record was still open: close() it first");
    }

    bool is_boundary(std::size_t at) const {
        const char* p = data();
        const char* target = p + at;
        while (p < target) {
            p = skip_one(p);
        }
        return p == target;
    }
    static const char* skip_one(const char* p) {
        unsigned tag = static_cast<unsigned char>(*p);
        const char* next = nullptr;
        [&]<std::size_t... I>(std::index_sequence<I...>) {
            ((tag == I ? (next = detail::record_io<detail::kind_at<I, Ks...>>::skip(p + 1), 0) : 0), ...);
        }(std::make_index_sequence<K>{});
        return next ? next : p + 1;
    }

    // One record: its tag picks the kind. Up to 8 kinds are tested in turn (faster
    // than a jump table on random kinds); more are split in halves. In release builds
    // the last candidate is taken without testing, as a switch's default would be.
    template <bool Edit, class F> static const char* dispatch(const char* p, F& f) {
        unsigned tag = static_cast<unsigned char>(*p);
        assert(tag < K && "a record with an unknown tag: memory overwritten?");
        (void)tag;
        if constexpr (K <= 8) {
            return chain<Edit, 0>(tag, p, f);
        } else {
            return halves<Edit, 0, K>(tag, p, f);
        }
    }
    template <bool Edit, std::size_t I, class F>
    static const char* chain(unsigned tag, const char* p, F& f) {
        if constexpr (I + 1 == K) {
            return visit<Edit, I>(p, f);
        } else {
            if (tag == I) {
                return visit<Edit, I>(p, f);
            }
            return chain<Edit, I + 1>(tag, p, f);
        }
    }
    template <bool Edit, std::size_t Lo, std::size_t Hi, class F>
    static const char* halves(unsigned tag, const char* p, F& f) {
        if constexpr (Hi - Lo == 1) {
            return visit<Edit, Lo>(p, f);
        } else {
            constexpr std::size_t mid = Lo + (Hi - Lo) / 2;
            if (tag < mid) {
                return halves<Edit, Lo, mid>(tag, p, f);
            }
            return halves<Edit, mid, Hi>(tag, p, f);
        }
    }
    template <bool Edit, std::size_t I, class F>
    static const char* visit(const char* p, F& f) {
        using T = detail::kind_at<I, Ks...>;
        using io = detail::record_io<T>;
        T v;
        const char* next = io::read(p + 1, v);
        if constexpr (Edit) {
            f(v);
            io::write_back(const_cast<char*>(p + 1), v);
        } else {
            f(std::as_const(v));
        }
        return next;
    }
};

template <class... Ks>
template <class T>
class RecordBuf<Ks...>::Open {
    using io = detail::record_io<T>;
    static_assert(io::has_seq, "open: this kind has no Text or Array to grow");
    static constexpr std::size_t G = io::last_seq;
    using Seq = typename io::template field<G>;
    using Elem = typename detail::seq_traits<Seq>::elem;
    using Len = typename detail::seq_traits<Seq>::len;

public:
    Open(const Open&) = delete;
    Open& operator=(const Open&) = delete;
    ~Open() {
        if (buf_) {
            close();
        }
    }

    // Adds one element, or several, to the growing Text or Array.
    void append(const Elem& e) { std::memcpy(room(1), &e, sizeof e); }
    void append(const Elem* e, std::size_t n) {
        if (n) {
            std::memcpy(room(n), e, n * sizeof(Elem));
        }
    }
    void append(std::string_view s) requires std::is_same_v<Elem, char> { append(s.data(), s.size()); }

    std::size_t size() const { return (buf_->buf_.size() - start_) / sizeof(Elem); }


    T close() {
        if (!buf_) [[unlikely]] {
            rule_violation("RecordBuf::Open::close() called twice");
        }
        RecordBuf& b = *buf_;
        std::size_t n = size();
        io::template store_len<Len>(b.data_mut() + len_at_, n);
        auto t = detail::tie_fields<io::N>(v_);
        detail::seq_access::p(std::get<G>(t)) = b.data_mut() + start_;
        detail::seq_access::n(std::get<G>(t)) = n;
        detail::seq_access::room(std::get<G>(t)) = false;
        if constexpr (G + 1 < io::N) {
            std::size_t tail = 0;
            io::template each_in<G + 1, io::N>(v_, [&](auto& f) {
                using F = std::remove_cvref_t<decltype(f)>;
                if constexpr (detail::is_seq_v<F>) {
                    tail += sizeof(typename detail::seq_traits<F>::len) +
                            detail::seq_access::n(f) * sizeof(typename detail::seq_traits<F>::elem);
                } else {
                    tail += sizeof f;
                }
            });
            char* p = reinterpret_cast<char*>(b.buf_.extend(tail));
            if (!p) [[unlikely]] {
                rule_violation("a RecordBuf ran out of memory (its stack's reservation is full)");
            }
            io::template write<G + 1, io::N>(p, v_);
        }
        b.open_ = false;
        buf_ = nullptr;
        return v_;
    }

private:
    friend class RecordBuf;
    RecordBuf* buf_;
    T v_;
    std::size_t len_at_ = 0;
    std::size_t start_ = 0;

    Open(RecordBuf& b, T v) : buf_(&b), v_(v) {
        constexpr std::size_t tag = detail::index_of<T, Ks...>();
        static_assert(tag < K, "open: this kind isn't one of the RecordBuf's kinds");
        b.check_not_open("open");
        // The tag, the fields before the growing one, and room for its length.
        std::size_t head = 1 + sizeof(Len);
        io::template each_in<0, G>(v_, [&](auto& f) {
            using F = std::remove_cvref_t<decltype(f)>;
            if constexpr (detail::is_seq_v<F>) {
                head += sizeof(typename detail::seq_traits<F>::len) +
                        detail::seq_access::n(f) * sizeof(typename detail::seq_traits<F>::elem);
            } else {
                head += sizeof f;
            }
        });
        char* p = reinterpret_cast<char*>(b.buf_.extend(head));
        if (!p) [[unlikely]] {
            rule_violation("a RecordBuf ran out of memory (its stack's reservation is full)");
        }
        *p = static_cast<char>(tag);
        char* q = io::template write<0, G>(p + 1, v_);
        len_at_ = static_cast<std::size_t>(q - b.data_mut());
        start_ = len_at_ + sizeof(Len);
        b.open_ = true;
        // What the growing field already holds is its first elements.
        auto t = detail::tie_fields<io::N>(v_);
        auto& g = std::get<G>(t);
        if (detail::seq_access::room(g)) [[unlikely]] {
            rule_violation("open: the growing Text or Array starts with elements, not room(n)");
        }
        append(reinterpret_cast<const Elem*>(detail::seq_access::p(g)), detail::seq_access::n(g));
    }

    char* room(std::size_t n) {
        char* p = reinterpret_cast<char*>(buf_->buf_.extend(n * sizeof(Elem)));
        if (!p) [[unlikely]] {
            rule_violation("a RecordBuf ran out of memory (its stack's reservation is full)");
        }
        return p;
    }
};

} // namespace topstack
