#pragma once
// CompactStack<T>: a LIFO stack that keeps its elements compressed, for deep stacks where
// memory matters, while push, pop and top run at about plain speed.
//
//   topstack::CompactStack<std::uint64_t> st;        // codec picked from the type
//   st.push(x);                                      // false if out of space
//   st.top(); st.pop(); st.peek(depth); st.at(i);
//   auto m = st.mark(); ...; st.rewind(m);           // Stack's API, typed
//   std::uint64_t* p = st.make(topstack::pinned, x); // a pointer that lasts until popped
//
// How it holds its elements: the top of the stack (the block being filled and
// plain_blocks blocks below it, 4096 elements each) is plain, so push, pop and top touch
// only plain memory. When the plain part is full, the next push encodes its oldest block
// into a byte buffer; when pops empty it, the newest encoded block is decoded back. A
// stack that goes up and down across a block boundary moves a whole block before it
// encodes or decodes again. Reads deep below the top (peek, at, get) go through a small
// cache of decoded runs of 128 elements, which grows while it misses (cstack::Cache).
//
// Elements must be trivially copyable. Codecs (the second template parameter), all in
// namespace topstack::cstack:
// - DeltaPack<Int>: integers, per run of 128, as deltas or as offsets from the smallest,
//   bit-packed. Sorted ids and timestamps shrink 4 to 10 times. The default for integers.
// - Columns<S>: plain structs of integer, enum, float and bool fields; each field is a
//   column stored with DeltaPack. The default for such structs.
// - Raw<T>: elements as they are (no compression). The default for anything else.
// A codec is a class with `block` (elements per block, a multiple of 128), bound(n),
// encode(in, n, out) -> bytes, decode(in, bytes, n, out), get_range(in, bytes, n, i,
// count, out) and get_one(in, bytes, n, i).
#include <topstack/grow_buf.hpp>
#include <topstack/records.hpp>
#include <topstack/stack.hpp>
#include <topstack/stack_set.hpp>

#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <optional>
#include <tuple>
#include <type_traits>
#include <utility>
#include <vector>

#ifndef TOPSTACK_HOT_INLINE
#  if defined(_MSC_VER) && !defined(__clang__)
#    define TOPSTACK_HOT_INLINE __forceinline
#  else
#    define TOPSTACK_HOT_INLINE [[gnu::always_inline]] inline
#  endif
#endif

namespace topstack {

template <class T, class Codec> class CompactStack;

namespace cstack {
// The codec tag of CompactStack<> (no element type, records found by their size tags).
struct Records {};

// The Stack that a topstack::Scope on a CompactStack marks: taken from the CompactStack's
// StackSet the first time a Scope asks, and given back with the CompactStack. It holds
// only the Scopes' rewind records, so it stays tiny.
class ScopeStack {
public:
    explicit ScopeStack(StackSet& set) : set_(&set) {}
    ~ScopeStack() {
        if (lent_ > 0) set_->give_back(lent_);
    }
    ScopeStack(const ScopeStack&) = delete;
    ScopeStack& operator=(const ScopeStack&) = delete;
    Stack& get() {
        if (lent_ < 0) [[unlikely]] {
            lent_ = set_->take();
            if (lent_ < 0) {
                std::fprintf(stderr, "topstack: the OS refused to reserve a stack for a CompactStack's Scope\n");
                std::abort();
            }
        }
        return set_->at(lent_);
    }
private:
    StackSet* set_;
    int lent_ = -1;
};
}

// The parts of CompactStack: codecs, block storage and the decoded cache.
namespace cstack {

namespace detail {

    inline std::uint64_t load64(const unsigned char* p) {
        std::uint64_t v;
        std::memcpy(&v, p, 8);
        return v;
    }
    inline void store64(unsigned char* p, std::uint64_t v) { std::memcpy(p, &v, 8); }
    inline std::uint32_t load32(const unsigned char* p) {
        std::uint32_t v;
        std::memcpy(&v, p, 4);
        return v;
    }

    // Four 64-bit and four 32-bit lanes: SSE2 or AVX2 (or NEON) through the compiler's
    // vector extensions, with no intrinsics.
    typedef std::uint64_t v4u64 __attribute__((vector_size(32)));
    typedef std::uint32_t v4u32 __attribute__((vector_size(16)));
    // (Vectors are passed by reference: by value they would depend on -mavx.)
    inline void load_lanes(const unsigned char* p, v4u64& v) {
        v4u32 w;
        std::memcpy(&w, p, 16);
        v = __builtin_convertvector(w, v4u64);
    }

    // A run of 128 values of W bits, in 4 lanes: value k is value k / 4 of lane k % 4.
    // Each lane's 32 values are packed into W 32-bit words, low bits first, and the
    // lanes' words are interleaved (word j of lane l at byte 16 * j + 4 * l), so 16 * W
    // bytes in all, and one 16-byte load gives the same word of all four lanes.
    template <unsigned W> void pack128(const std::uint64_t* in, unsigned char* out) {
        if constexpr (W > 0) {
            v4u32 w[W] = {};
#if defined(__clang__)
#pragma clang loop unroll(full)
#elif defined(__GNUC__)
#pragma GCC unroll 32
#endif
            for (unsigned idx = 0; idx < 32; ++idx) {
                const unsigned b = idx * W, j = b >> 5, off = b & 31;
                v4u64 v;
                std::memcpy(&v, in + 4 * idx, 32);
                w[j] |= __builtin_convertvector(v << off, v4u32);
                if (off + W > 32) {
                    w[j + 1] |= __builtin_convertvector(v >> (32 - off), v4u32);
                }
                if (off + W > 64) {
                    w[j + 2] |= __builtin_convertvector(v >> (64 - off), v4u32);
                }
            }
            std::memcpy(out, w, 16 * W);
        }
    }

    // The 4 values idx * 4 .. idx * 4 + 3 of a packed run.
    template <unsigned W> inline void lanes_at(const unsigned char* in, unsigned idx, v4u64& v) {
        if constexpr (W == 0) {
            v = v4u64{};
        } else {
            constexpr std::uint64_t mask = W == 64 ? ~std::uint64_t(0) : (std::uint64_t(1) << W) - 1;
            const unsigned b = idx * W, j = b >> 5, off = b & 31;
            v4u64 t;
            load_lanes(in + 16 * j, v);
            v >>= off;
            if (off + W > 32) {
                load_lanes(in + 16 * j + 16, t);
                v |= t << (32 - off);
            }
            if (off + W > 64) {
                load_lanes(in + 16 * j + 32, t);
                v |= t << (64 - off);
            }
            v &= mask;
        }
    }
    template <class U> inline void store_lanes(U* out, const v4u64& v) {
        if constexpr (sizeof(U) == 8) {
            std::memcpy(out, &v, 32);
        } else {
            typedef U vu __attribute__((vector_size(4 * sizeof(U))));
            vu n = __builtin_convertvector(v, vu);
            std::memcpy(out, &n, sizeof n);
        }
    }

    // All 128 values of a run, as deltas: out[0] = first, out[k] = out[k - 1] +
    // (packed[k] + dmin). (packed[0] is 0.) The running sum is done 4 at a time.
#if defined(__clang__)
#define TOPSTACK_UNROLL_32 _Pragma("clang loop unroll(full)")
#elif defined(__GNUC__)
#define TOPSTACK_UNROLL_32 _Pragma("GCC unroll 32")
#else
#define TOPSTACK_UNROLL_32
#endif
    template <unsigned W, class U>
    void unpack128(const unsigned char* in, U first, U dmin, U* out) {
        const v4u64 zero{};
        v4u64 carry = zero + static_cast<std::uint64_t>(static_cast<U>(first - dmin));
        TOPSTACK_UNROLL_32
        for (unsigned idx = 0; idx < 32; ++idx) {
            v4u64 s;
            lanes_at<W>(in, idx, s);
            s += static_cast<std::uint64_t>(dmin);
            s += __builtin_shufflevector(zero, s, 0, 4, 5, 6);
            s += __builtin_shufflevector(zero, s, 0, 1, 4, 5);
            s += carry;
            store_lanes(out + 4 * idx, s);
            carry = __builtin_shufflevector(s, s, 3, 3, 3, 3);
        }
    }
    // All 128 values of a run, as a frame of reference: out[k] = base + packed[k].
    template <unsigned W, class U>
    void unpack_for128(const unsigned char* in, U base, U, U* out) {
        const v4u64 b = v4u64{} + static_cast<std::uint64_t>(base);
        TOPSTACK_UNROLL_32
        for (unsigned idx = 0; idx < 32; ++idx) {
            v4u64 v;
            lanes_at<W>(in, idx, v);
            v += b;
            store_lanes(out + 4 * idx, v);
        }
    }
    // packed[0] + ... + packed[k] of a run (k < 128), 4 at a time.
    template <unsigned W> std::uint64_t sum128(const unsigned char* in, unsigned k) {
        v4u64 acc{}, v;
        unsigned full = (k + 1) / 4;
        for (unsigned idx = 0; idx < full; ++idx) {
            lanes_at<W>(in, idx, v);
            acc += v;
        }
        std::uint64_t t = acc[0] + acc[1] + acc[2] + acc[3];
        if ((k + 1) % 4) {
            lanes_at<W>(in, full, v);
            for (unsigned l = 0; l < (k + 1) % 4; ++l) {
                t += v[l];
            }
        }
        return t;
    }
    template <std::size_t... W>
    constexpr auto sum_table(std::index_sequence<W...>) {
        using Fn = std::uint64_t (*)(const unsigned char*, unsigned);
        return std::array<Fn, sizeof...(W)>{&sum128<static_cast<unsigned>(W)>...};
    }
    // Value k of a packed run of width w (k < 128).
    inline std::uint64_t extract_run(const unsigned char* in, unsigned w, unsigned k) {
        if (w == 0) {
            return 0;
        }
        const unsigned b = (k >> 2) * w, j = b >> 5, off = b & 31;
        const unsigned char* p = in + 16 * j + 4 * (k & 3);
        std::uint64_t v = load32(p) >> off;
        if (off + w > 32) {
            v |= std::uint64_t(load32(p + 16)) << (32 - off);
        }
        if (off + w > 64) {
            v |= std::uint64_t(load32(p + 32)) << (64 - off);
        }
        return w == 64 ? v : v & ((std::uint64_t(1) << w) - 1);
    }

    // n values of w bits, packed low bits first into 8 * ceil(n * w / 64) bytes; read
    // back with extract. For per-run headers.
    inline std::size_t packed_bytes(std::size_t n, unsigned w) { return 8 * ((n * w + 63) / 64); }
    inline std::size_t pack_bits(const std::uint64_t* in, std::size_t n, unsigned w, unsigned char* out) {
        std::size_t bytes = packed_bytes(n, w);
        std::memset(out, 0, bytes);
        for (std::size_t k = 0; k < n; ++k) {
            std::size_t bit = k * w, word = bit >> 6;
            unsigned off = bit & 63;
            store64(out + 8 * word, load64(out + 8 * word) | (in[k] << off));
            if (off + w > 64) {
                store64(out + 8 * word + 8, load64(out + 8 * word + 8) | (in[k] >> (64 - off)));
            }
        }
        return bytes;
    }
    inline std::uint64_t extract(const unsigned char* in, unsigned w, std::size_t k) {
        if (w == 0) {
            return 0;
        }
        std::size_t bit = k * w, word = bit >> 6;
        unsigned off = bit & 63;
        std::uint64_t v = load64(in + 8 * word) >> off;
        if (off + w > 64) {
            v |= load64(in + 8 * word + 8) << (64 - off);
        }
        return w == 64 ? v : v & ((std::uint64_t(1) << w) - 1);
    }

    template <class U, std::size_t... W>
    constexpr auto unpack_table(std::index_sequence<W...>) {
        using Fn = void (*)(const unsigned char*, U, U, U*);
        return std::array<Fn, 2 * sizeof...(W)>{&unpack128<static_cast<unsigned>(W), U>...,
                                                &unpack_for128<static_cast<unsigned>(W), U>...};
    }
    template <std::size_t... W>
    constexpr auto pack_table(std::index_sequence<W...>) {
        using Fn = void (*)(const std::uint64_t*, unsigned char*);
        return std::array<Fn, sizeof...(W)>{&pack128<static_cast<unsigned>(W)>...};
    }

    template <std::size_t N> struct uint_of_size;
    template <> struct uint_of_size<1> { using type = std::uint8_t; };
    template <> struct uint_of_size<2> { using type = std::uint16_t; };
    template <> struct uint_of_size<4> { using type = std::uint32_t; };
    template <> struct uint_of_size<8> { using type = std::uint64_t; };
}

// Integers, per run of 128 values, whichever of two forms is smaller:
// - deltas: the first value, the smallest difference between neighbors (dmin), and each
//   difference minus dmin, bit-packed (sorted ids, timestamps);
// - frame of reference: the smallest value, and each value minus it, bit-packed
//   (values in a small range in any order, link distances). Reading one value is then a
//   single bit extraction.
// Layout of a block of m runs:
//   2 bytes: wb, wd (widths of the packed bases and dmins below)
//   base0, dmin0 (sizeof(T) each): the smallest base and dmin of the block
//   m width bytes (high bit set: frame of reference)
//   m bases (each run's first value, or its smallest), minus base0, in wb bits each
//   m dmins minus dmin0, in wd bits each (frame-of-reference runs store dmin0)
//   the packed runs, 16 * width bytes each (see pack128)
// Bases and dmins of nearby runs are close, so this header costs a few bytes per run
// rather than 2 * sizeof(T) + 1.
template <class T>
struct DeltaPack {
    static_assert(std::is_integral_v<T> && !std::is_same_v<T, bool>, "DeltaPack: integers only");
    using U = std::make_unsigned_t<T>;
    using S = std::make_signed_t<T>;
    static constexpr std::size_t block = 4096;
    static constexpr std::size_t run = 128;
    static constexpr unsigned bits = sizeof(T) * 8;
    static constexpr unsigned char ref_mode = 0x80;

    static constexpr std::size_t bound(std::size_t n) {
        std::size_t m = (n + run - 1) / run;
        return 2 + 2 * sizeof(T) + m + 2 * 8 * ((m * bits + 63) / 64) + m * 16 * bits;
    }

    std::size_t encode(const T* in, std::size_t n, unsigned char* out) const {
        static constexpr auto pack = detail::pack_table(std::make_index_sequence<65>{});
        const std::size_t m = (n + run - 1) / run;
        if (m == 0) {
            std::memset(out, 0, 2 + 2 * sizeof(T));
            return 2 + 2 * sizeof(T);
        }
        std::uint64_t vals[run];
        unsigned char wid[block / run];
        T base[block / run];
        S dmn[block / run];
        // pick each run's form
        for (std::size_t j = 0; j < m; ++j) {
            const T* x = in + j * run;
            std::size_t cnt = std::min(run, n - j * run);
            S dmin = std::numeric_limits<S>::max();
            T lo = x[0], hi = x[0];
            for (std::size_t k = 1; k < cnt; ++k) {
                S d = static_cast<S>(static_cast<U>(static_cast<U>(x[k]) - static_cast<U>(x[k - 1])));
                dmin = std::min(dmin, d);
                lo = std::min(lo, x[k]);
                hi = std::max(hi, x[k]);
            }
            if (cnt == 1) {
                dmin = 0;
            }
            std::uint64_t any = 0;
            for (std::size_t k = 1; k < cnt; ++k) {
                U d = static_cast<U>(static_cast<U>(x[k]) - static_cast<U>(x[k - 1]));
                any |= static_cast<U>(d - static_cast<U>(dmin));
            }
            unsigned wd = static_cast<unsigned>(std::bit_width(any));
            unsigned wr = static_cast<unsigned>(std::bit_width(static_cast<U>(static_cast<U>(hi) - static_cast<U>(lo))));
            bool by_ref = wr <= wd;
            wid[j] = static_cast<unsigned char>((by_ref ? wr : wd) | (by_ref ? ref_mode : 0));
            base[j] = by_ref ? lo : x[0];
            dmn[j] = dmin;
        }
        // header: bases and dmins relative to the block's smallest
        T b0 = base[0];
        S d0 = std::numeric_limits<S>::max();
        bool any_delta = false;
        for (std::size_t j = 0; j < m; ++j) {
            b0 = std::min(b0, base[j]);
            if (!(wid[j] & ref_mode)) {
                d0 = std::min(d0, dmn[j]);
                any_delta = true;
            }
        }
        if (!any_delta) {
            d0 = 0;
        }
        std::uint64_t ob[block / run], od[block / run], bor = 0, dor = 0;
        for (std::size_t j = 0; j < m; ++j) {
            ob[j] = static_cast<U>(static_cast<U>(base[j]) - static_cast<U>(b0));
            od[j] = (wid[j] & ref_mode) ? 0 : static_cast<U>(static_cast<U>(dmn[j]) - static_cast<U>(d0));
            bor |= ob[j];
            dor |= od[j];
        }
        unsigned wb = static_cast<unsigned>(std::bit_width(bor)), wdd = static_cast<unsigned>(std::bit_width(dor));
        unsigned char* p = out;
        *p++ = static_cast<unsigned char>(wb);
        *p++ = static_cast<unsigned char>(wdd);
        std::memcpy(p, &b0, sizeof(T));
        p += sizeof(T);
        std::memcpy(p, &d0, sizeof(T));
        p += sizeof(T);
        std::memcpy(p, wid, m);
        p += m;
        p += detail::pack_bits(ob, m, wb, p);
        p += detail::pack_bits(od, m, wdd, p);
        // runs
        for (std::size_t j = 0; j < m; ++j) {
            const T* x = in + j * run;
            std::size_t cnt = std::min(run, n - j * run);
            unsigned w = wid[j] & ~ref_mode;
            if (wid[j] & ref_mode) {
                for (std::size_t k = 0; k < cnt; ++k) {
                    vals[k] = static_cast<U>(static_cast<U>(x[k]) - static_cast<U>(base[j]));
                }
            } else {
                vals[0] = 0;
                for (std::size_t k = 1; k < cnt; ++k) {
                    U d = static_cast<U>(static_cast<U>(x[k]) - static_cast<U>(x[k - 1]));
                    vals[k] = static_cast<U>(d - static_cast<U>(dmn[j]));
                }
            }
            for (std::size_t k = cnt; k < run; ++k) {
                vals[k] = 0;
            }
            pack[w](vals, p);
            p += 16 * w;
        }
        return static_cast<std::size_t>(p - out);
    }

    void decode(const unsigned char* in, std::size_t bytes, std::size_t n, T* out) const {
        decode_runs(in, bytes, n, 0, (n + run - 1) / run, out);
    }

    // Values [i, i + count) of the block into out.
    void get_range(const unsigned char* in, std::size_t bytes, std::size_t n, std::size_t i,
                   std::size_t count, T* out) const {
        if (count == 0) {
            return;
        }
        std::size_t j0 = i / run, j1 = (i + count - 1) / run + 1;
        if (i % run == 0 && (count % run == 0 || i + count == n)) {
            decode_runs(in, bytes, n, j0, j1, out);
            return;
        }
        T tmp[run];
        for (std::size_t j = j0; j < j1; ++j) {
            decode_runs(in, bytes, n, j, j + 1, tmp);
            std::size_t from = std::max(i, j * run), to = std::min(i + count, (j + 1) * run);
            std::memcpy(out + (from - i), tmp + (from - j * run), (to - from) * sizeof(T));
        }
    }

    T get_one(const unsigned char* in, std::size_t, std::size_t n, std::size_t i) const {
        Head h(in, n);
        std::size_t j = i / run;
        const unsigned char* data = h.data;
        for (std::size_t k = 0; k < j; ++k) {
            data += 16 * (h.widths[k] & ~ref_mode);
        }
        U base = h.base(j);
        unsigned w = h.widths[j] & ~ref_mode;
        if (h.widths[j] & ref_mode) {
            return static_cast<T>(static_cast<U>(base + static_cast<U>(detail::extract_run(data, w, static_cast<unsigned>(i % run)))));
        }
        static constexpr auto sum = detail::sum_table(std::make_index_sequence<bits + 1>{});
        unsigned k = static_cast<unsigned>(i % run);
        return static_cast<T>(static_cast<U>(base + static_cast<U>(h.dmin(j) * static_cast<U>(k)) +
                                             static_cast<U>(sum[w](data, k))));
    }

private:
    struct Head {
        unsigned wb, wd;
        U b0, d0;
        const unsigned char* widths;
        const unsigned char* bases;
        const unsigned char* dmins;
        const unsigned char* data;
        Head(const unsigned char* in, std::size_t n) {
            std::size_t m = (n + run - 1) / run;
            wb = in[0];
            wd = in[1];
            std::memcpy(&b0, in + 2, sizeof(T));
            std::memcpy(&d0, in + 2 + sizeof(T), sizeof(T));
            widths = in + 2 + 2 * sizeof(T);
            bases = widths + m;
            dmins = bases + detail::packed_bytes(m, wb);
            data = dmins + detail::packed_bytes(m, wd);
        }
        U base(std::size_t j) const { return static_cast<U>(b0 + static_cast<U>(detail::extract(bases, wb, j))); }
        U dmin(std::size_t j) const { return static_cast<U>(d0 + static_cast<U>(detail::extract(dmins, wd, j))); }
    };

    // Runs [j0, j1) of the block, written from out[0].
    void decode_runs(const unsigned char* in, std::size_t, std::size_t n, std::size_t j0, std::size_t j1, T* out) const {
        static constexpr auto unpack = detail::unpack_table<U>(std::make_index_sequence<bits + 1>{});
        Head h(in, n);
        const unsigned char* data = h.data;
        for (std::size_t j = 0; j < j0; ++j) {
            data += 16 * (h.widths[j] & ~ref_mode);
        }
        for (std::size_t j = j0; j < j1; ++j) {
            std::size_t cnt = std::min(run, n - j * run);
            unsigned w = h.widths[j] & ~ref_mode;
            unsigned slot = (h.widths[j] & ref_mode) ? bits + 1 + w : w;
            U* dst = reinterpret_cast<U*>(out + (j - j0) * run);
            if (cnt == run) {
                unpack[slot](data, h.base(j), h.dmin(j), dst);
            } else {
                alignas(32) U tmp[run];
                unpack[slot](data, h.base(j), h.dmin(j), tmp);
                std::memcpy(dst, tmp, cnt * sizeof(U));
            }
            data += 16 * w;
        }
    }
};

// Plain structs whose fields are integers, enums, floats or bools: each field becomes a
// column of unsigned integers of its size (floats by their bits), stored with DeltaPack.
// Layout: a 4-byte size per column, then the columns.
template <class T>
struct Columns {
    static constexpr std::size_t fields = ::topstack::detail::count_fields<T>();
    static_assert(fields >= 1, "Columns: a plain struct with at least one field");
    static constexpr std::size_t block = 4096;
    using Tie = decltype(::topstack::detail::tie_fields<fields>(std::declval<T&>()));
    template <std::size_t I> using field_t = std::remove_cvref_t<std::tuple_element_t<I, Tie>>;
    template <std::size_t I> using col_t = typename detail::uint_of_size<sizeof(field_t<I>)>::type;

    template <std::size_t... I>
    static constexpr bool all_ok(std::index_sequence<I...>) {
        return ((std::is_arithmetic_v<field_t<I>> || std::is_enum_v<field_t<I>>) && ...);
    }
    static_assert(all_ok(std::make_index_sequence<fields>{}),
                  "Columns: every field must be an integer, enum, float or bool (use Raw<T> otherwise)");

    template <std::size_t I> static std::size_t offset() {
        alignas(T) unsigned char raw[sizeof(T)];
        T& t = *reinterpret_cast<T*>(raw);
        auto tie = ::topstack::detail::tie_fields<fields>(t);
        return static_cast<std::size_t>(reinterpret_cast<unsigned char*>(&std::get<I>(tie)) - raw);
    }

    static constexpr std::size_t bound(std::size_t n) {
        return [&]<std::size_t... I>(std::index_sequence<I...>) {
            return 4 * fields + (DeltaPack<col_t<I>>::bound(n) + ...);
        }(std::make_index_sequence<fields>{});
    }

    std::size_t encode(const T* in, std::size_t n, unsigned char* out) const {
        unsigned char* p = out + 4 * fields;
        [&]<std::size_t... I>(std::index_sequence<I...>) {
            ((p = encode_col<I>(in, n, out, p)), ...);
        }(std::make_index_sequence<fields>{});
        return static_cast<std::size_t>(p - out);
    }
    void decode(const unsigned char* in, std::size_t bytes, std::size_t n, T* out) const {
        get_range(in, bytes, n, 0, n, out);
    }
    void get_range(const unsigned char* in, std::size_t, std::size_t n, std::size_t i, std::size_t count,
                   T* out) const {
        const unsigned char* p = in + 4 * fields;
        [&]<std::size_t... I>(std::index_sequence<I...>) {
            ((p = decode_col<I>(in, n, i, count, out, p)), ...);
        }(std::make_index_sequence<fields>{});
    }
    T get_one(const unsigned char* in, std::size_t, std::size_t n, std::size_t i) const {
        alignas(T) unsigned char raw[sizeof(T)] = {};
        const unsigned char* p = in + 4 * fields;
        [&]<std::size_t... I>(std::index_sequence<I...>) {
            ((p = get_col<I>(in, n, i, raw, p)), ...);
        }(std::make_index_sequence<fields>{});
        T t;
        std::memcpy(&t, raw, sizeof(T));
        return t;
    }

private:
    static inline thread_local std::uint64_t scratch_[block];

    template <std::size_t I>
    unsigned char* encode_col(const T* in, std::size_t n, unsigned char* head, unsigned char* p) const {
        using Col = col_t<I>;
        static const std::size_t off = offset<I>();
        Col* col = reinterpret_cast<Col*>(scratch_);
        const unsigned char* src = reinterpret_cast<const unsigned char*>(in) + off;
        for (std::size_t i = 0; i < n; ++i) {
            Col v;
            std::memcpy(&v, src + i * sizeof(T), sizeof(Col));
            col[i] = v;
        }
        std::uint32_t used = static_cast<std::uint32_t>(DeltaPack<Col>{}.encode(col, n, p));
        std::memcpy(head + 4 * I, &used, 4);
        return p + used;
    }
    template <std::size_t I>
    const unsigned char* decode_col(const unsigned char* head, std::size_t n, std::size_t i, std::size_t count,
                                    T* out, const unsigned char* p) const {
        using Col = col_t<I>;
        static const std::size_t off = offset<I>();
        std::uint32_t used;
        std::memcpy(&used, head + 4 * I, 4);
        Col* col = reinterpret_cast<Col*>(scratch_);
        DeltaPack<Col>{}.get_range(p, used, n, i, count, col);
        unsigned char* dst = reinterpret_cast<unsigned char*>(out) + off;
        for (std::size_t k = 0; k < count; ++k) {
            Col v = col[k];
            std::memcpy(dst + k * sizeof(T), &v, sizeof(Col));
        }
        return p + used;
    }
    template <std::size_t I>
    const unsigned char* get_col(const unsigned char* head, std::size_t n, std::size_t i,
                                 unsigned char* raw, const unsigned char* p) const {
        using Col = col_t<I>;
        static const std::size_t off = offset<I>();
        std::uint32_t used;
        std::memcpy(&used, head + 4 * I, 4);
        Col v = DeltaPack<Col>{}.get_one(p, used, n, i);
        std::memcpy(raw + off, &v, sizeof(Col));
        return p + used;
    }
};

// Stores elements as they are: for anything else that is trivially copyable.
template <class T>
struct Raw {
    static constexpr std::size_t block = 4096;
    static constexpr std::size_t bound(std::size_t n) { return n * sizeof(T); }
    std::size_t encode(const T* in, std::size_t n, unsigned char* out) const {
        std::memcpy(out, in, n * sizeof(T));
        return n * sizeof(T);
    }
    void decode(const unsigned char* in, std::size_t, std::size_t n, T* out) const {
        std::memcpy(out, in, n * sizeof(T));
    }
    void get_range(const unsigned char* in, std::size_t, std::size_t, std::size_t i, std::size_t count,
                   T* out) const {
        std::memcpy(out, in + i * sizeof(T), count * sizeof(T));
    }
    T get_one(const unsigned char* in, std::size_t, std::size_t, std::size_t i) const {
        T t;
        std::memcpy(&t, in + i * sizeof(T), sizeof(T));
        return t;
    }
};

namespace detail {
    template <class T> constexpr auto pick_codec() {
        if constexpr (std::is_void_v<T>) {
            return Records{};
        } else if constexpr (std::is_integral_v<T> && !std::is_same_v<T, bool>) {
            return DeltaPack<T>{};
        } else if constexpr (std::is_class_v<T> && std::is_aggregate_v<T>) {
            return Columns<T>{};
        } else {
            return Raw<T>{};
        }
    }
}

// DeltaPack for integers, Columns for plain structs, Raw for anything else.
template <class T>
using default_codec = decltype(detail::pick_codec<T>());

// The storage under CompactStack: the newest elements plain in a ring of window_ blocks,
// older ones encoded block by block in a byte buffer, with each block's offset in index_.
// Only full blocks are encoded (a stack never encodes a part-full one), so block b holds
// elements [b * block, (b + 1) * block).
template <class T, class Codec>
class Blocks {
    static_assert(std::is_trivially_copyable_v<T>, "CompactStack holds trivially copyable elements");
    static_assert(Codec::block % 128 == 0, "CompactStack: a codec's block must be a multiple of 128");

public:
    static constexpr std::size_t block = Codec::block;
    template <class X, class D> friend class Cache;
    template <class X, class D> friend class ::topstack::CompactStack;

    // plain_blocks: how many full blocks stay plain below the one being filled.
    explicit Blocks(StackSet& set, Codec codec = Codec{}, std::size_t plain_blocks = 0)
        : codec_(std::move(codec)), blob_(set), set_(&set), lent_(set.take()), window_(plain_blocks + 1) {
        if (lent_ < 0) {
            return;
        }
        Stack& s = set.at(lent_);
        mark_ = s.mark();
        tail_ = static_cast<T*>(s.alloc((window_ + 1) * block * sizeof(T), alignof(T)));
        if (!tail_) {
            return;
        }
        decoded_ = tail_ + window_ * block;
        index_.emplace(s);
        wr_ = tail_;
        wr_end_ = tail_ + block;
    }
    ~Blocks() { release(); }
    Blocks(const Blocks&) = delete;
    Blocks& operator=(const Blocks&) = delete;

    // Appends v; false if out of space (then v isn't added).
    bool push(const T& v) {
        if (wr_ == wr_end_) [[unlikely]] {
            if (!next_slot()) {
                return false;
            }
        }
        *wr_++ = v;
        ++tail_n_;
        return true;
    }
    // Appends n elements; false if out of space (then some may have been added).
    bool append(const T* p, std::size_t n) {
        while (n) {
            if (wr_ == wr_end_ && !next_slot()) {
                return false;
            }
            std::size_t k = std::min(n, static_cast<std::size_t>(wr_end_ - wr_));
            std::memcpy(wr_, p, k * sizeof(T));
            wr_ += k;
            tail_n_ += k;
            p += k;
            n -= k;
        }
        return true;
    }

    std::size_t size() const { return flushed_ + tail_n_; }
    bool empty() const { return size() == 0; }

    // A copy of element i: decodes just that element if it is encoded.
    T get(std::size_t i) const {
        assert(i < size() && "CompactStack: index past the end");
        if (i >= flushed_) {
            return *plain(i - flushed_);
        }
        std::size_t b = i / block;
        return codec_.get_one(blob_.begin() + (*index_)[b], block_bytes(b), block, i - b * block);
    }

    // Calls f(const T&) with each element, oldest first, decoding a block at a time.
    template <class F> void for_each(F&& f) const {
        std::size_t blocks = index_ ? index_->size() : 0;
        for (std::size_t b = 0; b < blocks; ++b) {
            decode_into(b, decoded_);
            for (std::size_t k = 0; k < block; ++k) {
                f(static_cast<const T&>(decoded_[k]));
            }
        }
        for (std::size_t j = 0; j < tail_n_; ++j) {
            f(static_cast<const T&>(*plain(j)));
        }
    }

    void clear() {
        if (!index_) {
            return;
        }
        blob_.clear();
        index_->clear();
        tail_n_ = flushed_ = 0;
        head_ = 0;
        set_writer();
    }
    // Keeps the first n elements. If that cuts into an encoded block, the block is
    // decoded back into the plain part.
    void truncate(std::size_t n) {
        if (n > size()) {
            rule_violation("CompactStack::truncate to more elements than the stack holds");
        }
        if (n >= flushed_) {
            tail_n_ = n - flushed_;
            set_writer();
            return;
        }
        std::size_t b = n / block;
        std::uint64_t at = (*index_)[b];
        decode_into(b, tail_);
        head_ = 0;
        tail_n_ = n - b * block;
        flushed_ = b * block;
        set_writer();
        blob_.truncate(at);
        index_->truncate(b);
    }

    // Encoded blocks, index, plain blocks and the decode block.
    std::size_t memory_bytes() const {
        return blob_.size() + (index_ ? index_->size() * sizeof(std::uint64_t) : 0) +
               (tail_ ? (window_ + 1) * block * sizeof(T) : 0);
    }

private:
    Codec codec_;
    GrowBuf<unsigned char> blob_;
    StackSet* set_ = nullptr;
    int lent_ = -1;
    Stack::Mark mark_{};
    // window_ slots of block elements, used as a ring: the plain elements are tail_n_
    // elements starting at slot head_. Only the last plain block can be part-full.
    T* tail_ = nullptr;
    T* decoded_ = nullptr;     // one more block, for for_each
    T* wr_ = nullptr;          // where push writes next
    T* wr_end_ = nullptr;      // end of its slot
    std::optional<GrowBuf<std::uint64_t>> index_;   // offset in blob_ of each block
    std::size_t window_ = 1;
    std::size_t head_ = 0;
    std::size_t tail_n_ = 0;
    std::size_t flushed_ = 0;  // elements encoded: whole blocks

    // The j-th plain element (0 is the oldest).
    T* plain(std::size_t j) const {
        std::size_t s = head_ + j / block;
        if (s >= window_) {
            s -= window_;
        }
        return tail_ + s * block + j % block;
    }
    // Points the writer at plain element tail_n_.
    void set_writer() {
        if (!tail_) {
            return;
        }
        std::size_t used = tail_n_ % block;
        if (tail_n_ != 0 && used == 0) {
            // the last plain block is full: the next push opens a slot
            wr_ = wr_end_ = plain(tail_n_ - 1) + 1;
        } else {
            wr_ = plain(tail_n_);
            wr_end_ = wr_ - used + block;
        }
    }
    // The slot being written is full (or there is none): open the next one, first
    // encoding the oldest plain block if all slots are in use.
    TOPSTACK_SLOW_PATH bool next_slot() {
        if (!tail_ || !index_) {
            return false;
        }
        if (tail_n_ == window_ * block && !flush_oldest()) {
            return false;
        }
        wr_ = plain(tail_n_);
        wr_end_ = wr_ + block;
        return true;
    }

    std::size_t block_bytes(std::size_t b) const {
        return (b + 1 < index_->size() ? (*index_)[b + 1] : blob_.size()) - (*index_)[b];
    }
    void decode_into(std::size_t b, T* out) const {
        codec_.decode(blob_.begin() + (*index_)[b], block_bytes(b), block, out);
    }

    // Encodes the oldest plain block, which is full.
    TOPSTACK_SLOW_PATH bool flush_oldest() {
        assert(tail_n_ >= block);
        const T* src = tail_ + head_ * block;
        std::size_t at = blob_.size();
        unsigned char* p = blob_.extend(codec_.bound(block));
        if (!p) {
            return false;
        }
        std::size_t used = codec_.encode(src, block, p);
        blob_.truncate(at + used);
        if (!index_->push(at)) {
            blob_.truncate(at);
            return false;
        }
        flushed_ += block;
        tail_n_ -= block;
        head_ = head_ + 1 == window_ ? 0 : head_ + 1;
        return true;
    }

    void release() {
        index_.reset();
        if (lent_ >= 0) {
            Stack& s = set_->at(lent_);
            if (tail_) {
                s.rewind(mark_);
            }
            set_->give_back(lent_);
            lent_ = -1;
        }
        tail_ = decoded_ = wr_ = wr_end_ = nullptr;
        tail_n_ = flushed_ = head_ = 0;
    }
};

struct Options {
    std::size_t start_bytes = std::size_t(64) << 10;   // decoded cache to begin with
    std::size_t max_bytes = std::size_t(4) << 20;      // it doubles up to this
    double target = 0.97;                              // grows while the hit rate is below
    bool second_touch = true;                          // keep a unit only when it's read twice
    bool measure = true;                               // bypass the cache where it doesn't pay
    bool always_bypass = false;                        // for measuring: never use the cache
};

struct Stats {
    std::uint64_t reads = 0;        // reads (top, pop, peek, at, get)
    std::uint64_t misses = 0;       // reads that had to decode (refills included)
    std::uint64_t ghost_hits = 0;   // misses on a unit evicted not long ago
    std::size_t bytes = 0;          // decoded cache now
    std::uint64_t cache_reads = 0;  // reads below the plain window, which went to the cache
    double cache_hit_rate() const { return cache_reads ? 1.0 - double(misses) / double(cache_reads) : 1.0; }
    double hit_rate() const { return reads ? 1.0 - double(misses) / double(reads) : 1.0; }
};

// The cache of decoded units over the encoded blocks, for reads below the plain top.
template <class T, class Codec>
class Cache {
    using Buf = Blocks<T, Codec>;

public:
    static constexpr std::size_t unit = 128;
    static constexpr unsigned ways = 4;   // the hit path compares 4 tags without branches
    static_assert(Buf::block % unit == 0, "CompactStack: units must not straddle blocks");
    static constexpr unsigned ghost_ways = 3 * ways;   // remembers 3x as many units as it holds
    static constexpr unsigned probe_rounds = 5;
    static constexpr std::uint64_t touched = std::uint64_t(1) << 63;   // ghost tag bit: read once, not kept

    Cache(StackSet& set, Options o) : opt_(o), mem_(set) {
        std::size_t per = unit * sizeof(T);
        std::size_t slots = std::bit_floor(std::max<std::size_t>(o.start_bytes / per, ways));
        max_slots_ = std::max(slots, std::bit_floor(std::max<std::size_t>(o.max_bytes / per, ways)));
        if (!layout(slots)) {
            rule_violation("CompactStack: out of memory for its decoded elements");
        }
        bypass_ = o.always_bypass;
    }
    Cache(const Cache&) = delete;
    Cache& operator=(const Cache&) = delete;

    // Element i of c, which is below c's plain window (i < c.flushed_).
    const T& at(const Buf& c, std::size_t i) {
        std::size_t d = i - last_start_;
        if (d < last_n_) [[likely]] {
            return last_[d];
        }
        if (bypass_) [[unlikely]] {
            return past(c, i);
        }
        std::size_t start = i / unit * unit;
        std::size_t s = set_of(start) * ways;
        std::uint64_t tag = start + 1;
        unsigned m = unsigned(tags_[s] == tag) | unsigned(tags_[s + 1] == tag) << 1 |
                     unsigned(tags_[s + 2] == tag) << 2 | unsigned(tags_[s + 3] == tag) << 3;
        if (m) [[likely]] {
            std::size_t slot = s + std::countr_zero(m);
            if (use_[slot] < 3) [[unlikely]] {
                ++use_[slot];
            }
            return data_[slot * unit + (i - start)];
        }
        return miss(c, i, start, s, tag);
    }

    // Forget units at or after element n (they were truncated or decoded back).
    void drop_from(std::size_t n) {
        for (std::size_t k = 0; k < slots_; ++k) {
            if (tags_[k] > n) {   // tag = start + 1
                tags_[k] = 0;
                use_[k] = 0;
            }
        }
        for (std::size_t k = 0; k < slots_ / ways * ghost_ways; ++k) {
            if ((ghosts_[k] & ~touched) > n) {
                ghosts_[k] = 0;
            }
        }
        if (last_start_ + last_n_ > n) {
            forget_last();
        }
    }
    void clear() { drop_from(0); }

    std::uint64_t misses = 0;
    std::uint64_t ghost_hits = 0;
    std::size_t bytes() const { return slots_ * unit * sizeof(T); }
    std::size_t meta_bytes() const { return slots_ * (sizeof(std::uint64_t) + 1) + slots_ / ways * (ghost_ways * sizeof(std::uint64_t) + 1); }

private:
    Options opt_;
    GrowBuf<std::max_align_t> mem_;
    T* data_ = nullptr;
    std::uint64_t* tags_ = nullptr;     // start + 1 of the unit in each slot, 0 = empty
    std::uint64_t* ghosts_ = nullptr;   // ghost_ways tags per set, a ring
    std::uint8_t* use_ = nullptr;       // 0..3
    std::uint8_t* ghost_at_ = nullptr;  // next ghost to overwrite, per set
    std::size_t slots_ = 0;
    std::size_t set_mask_ = 0;
    std::size_t max_slots_ = 0;
    // the last unit read: most reads hit it (scans, walks within a unit)
    std::size_t last_start_ = ~std::size_t(0);
    std::size_t last_n_ = 0;
    const T* last_ = nullptr;
    // for growing
    std::uint64_t window_reads_at_ = 0;
    std::uint64_t window_misses_ = 0;
    std::uint64_t window_ghosts_ = 0;
    bool tried_ = false;
    bool settle_ = false;     // the next window follows a growth: skip it
    std::chrono::steady_clock::time_point window_t0_{};
    // Measured bypass: every so often, while the hit rate is low, alternate windows of
    // reading through the cache and of reading past it (Blocks::get, as without a
    // cache) and keep whichever was faster. Alternating keeps a busy machine's noise out.
    bool bypass_ = false;
    unsigned probe_left_ = 0;            // windows of the probe still to run
    double probe_ns_[2][probe_rounds]{};  // [bypass][round] time per read
    unsigned since_probe_ = 64 - 8;       // windows since the last probe (first one early)
    double grew_from_ = -1;   // the hit rate before the last doubling, while doubling helps
    T one_{};

public:
    std::uint64_t* reads_counter = nullptr;   // the owner's read count, for the hit rate

private:
    void forget_last() {
        last_start_ = ~std::size_t(0);
        last_n_ = 0;
    }

    struct Parts {
        T* data;
        std::uint64_t* tags;
        std::uint64_t* ghosts;
        std::uint8_t* use;
        std::uint8_t* ghost_at;
    };
    static std::size_t words_for(std::size_t slots) {
        std::size_t sets = slots / ways;
        std::size_t b = slots * unit * sizeof(T) + (slots + sets * ghost_ways) * sizeof(std::uint64_t) + slots + sets;
        return (b + sizeof(std::max_align_t) - 1) / sizeof(std::max_align_t);
    }
    static Parts parts(void* p, std::size_t slots) {
        std::size_t sets = slots / ways;
        auto* b = static_cast<unsigned char*>(p);
        Parts r;
        r.data = reinterpret_cast<T*>(b);
        r.tags = reinterpret_cast<std::uint64_t*>(b + slots * unit * sizeof(T));
        r.ghosts = r.tags + slots;
        r.use = reinterpret_cast<std::uint8_t*>(r.ghosts + sets * ghost_ways);
        r.ghost_at = r.use + slots;
        return r;
    }
    void use_parts(const Parts& q, std::size_t slots) {
        data_ = q.data;
        tags_ = q.tags;
        ghosts_ = q.ghosts;
        use_ = q.use;
        ghost_at_ = q.ghost_at;
        slots_ = slots;
        set_mask_ = slots / ways - 1;
        forget_last();
    }

    // An empty table of `slots` slots.
    bool layout(std::size_t slots) {
        mem_.clear();
        auto* p = mem_.extend(words_for(slots));
        if (!p) {
            return false;
        }
        Parts q = parts(p, slots);
        std::fill(q.tags, q.tags + slots + slots / ways * ghost_ways, 0);
        std::fill(q.use, q.use + slots + slots / ways, 0);
        use_parts(q, slots);
        return true;
    }

    // A table of twice the slots that keeps every decoded unit (ghosts start over). The
    // new table is built above the old one in the same buffer, then moved down.
    bool double_size() { return resize_to(slots_ * 2); }
    // Moves the table to `slots` slots (twice or half as many), keeping the units that fit,
    // the more used first.
    bool resize_to(std::size_t slots) {
        std::size_t old_slots = slots_;
        auto* p = mem_.extend(words_for(slots));
        if (!p) {
            return false;
        }
        Parts o = parts(mem_.begin(), old_slots);   // extend doesn't move a GrowBuf
        Parts q = parts(p, slots);
        std::fill(q.tags, q.tags + slots + slots / ways * ghost_ways, 0);
        std::fill(q.use, q.use + slots + slots / ways, 0);
        std::size_t mask = slots / ways - 1;
        for (int pass = 0; pass < 2; ++pass) {
            for (std::size_t k = 0; k < old_slots; ++k) {
                if (!o.tags[k] || (pass == 0) != (o.use[k] >= 2)) {
                    continue;
                }
                std::size_t start = o.tags[k] - 1;
                std::size_t s = (static_cast<std::size_t>(((start / unit) * 0x9E3779B97F4A7C15ull) >> 32) & mask) * ways;
                for (unsigned w = 0; w < ways; ++w) {
                    if (!q.tags[s + w]) {
                        q.tags[s + w] = o.tags[k];
                        q.use[s + w] = o.use[k];
                        std::memcpy(q.data + (s + w) * unit, o.data + k * unit, unit * sizeof(T));
                        break;
                    }
                }
            }
        }
        std::memmove(mem_.begin(), p, words_for(slots) * sizeof(std::max_align_t));
        mem_.truncate(words_for(slots));
        use_parts(parts(mem_.begin(), slots), slots);
        return true;
    }

    // A unit's place among its set's ghosts: 0 .. ghost_ways-1, independent of the set.
    static std::size_t ghost_pos(std::size_t start) {
        std::uint64_t h = (start / unit) * 0xD6E8FEB86659FD93ull;
        return static_cast<std::size_t>(((h >> 32) * ghost_ways) >> 32);
    }
    std::size_t set_of(std::size_t start) const {
        return static_cast<std::size_t>(((start / unit) * 0x9E3779B97F4A7C15ull) >> 32) & set_mask_;
    }

    TOPSTACK_SLOW_PATH const T& miss(const Buf& c, std::size_t i, std::size_t start, std::size_t s, std::uint64_t tag) {
        ++misses;
        ++window_misses_;
        // Each set keeps ghost_ways recent tags, one place per unit (picked by a second
        // hash): a unit evicted lately, or (with the touched bit) read once and not kept.
        std::uint64_t& g = ghosts_[s / ways * ghost_ways + ghost_pos(start)];
        std::uint8_t admit = 0;
        if (g == tag) {   // evicted not long ago: a bigger cache would have hit
            ++ghost_hits;
            ++window_ghosts_;
            admit = 1;    // read again soon after it went: keep it longer this time
        } else if (g != (tag | touched) && opt_.second_touch) {
            // first touch: decode just the element, and note the unit
            g = tag | touched;
            if (window_misses_ >= 1024) {
                maybe_grow();
            }
            one_ = c.get(i);
            return one_;
        }
        g = 0;
        if (window_misses_ >= 1024 && maybe_grow()) {
            s = set_of(start) * ways;   // new table: place it there
        }
        // victim: an empty way, else the lowest use count; the others age by one
        unsigned v = 0;
        for (unsigned w = 0; w < ways; ++w) {
            if (tags_[s + w] == 0) {
                v = w;
                goto found;
            }
            if (use_[s + w] < use_[s + v]) {
                v = w;
            }
        }
        for (unsigned w = 0; w < ways; ++w) {
            if (w != v && use_[s + w]) {
                --use_[s + w];
            }
        }
        ghosts_[s / ways * ghost_ways + ghost_pos(tags_[s + v] - 1)] = tags_[s + v];
    found:
        std::size_t slot = s + v;
        std::size_t b = start / Buf::block;
        constexpr std::size_t n = unit;   // encoded blocks are full, so units are too
        T* out = data_ + slot * unit;
        c.codec_.get_range(c.blob_.begin() + (*c.index_)[b], c.block_bytes(b), Buf::block, start - b * Buf::block, n, out);
        tags_[slot] = tag;
        use_[slot] = admit;
        last_start_ = start;
        last_n_ = n;
        last_ = out;
        return out[i - start];
    }

    // A read past the cache, while bypassing: decodes just element i.
    [[gnu::noinline]] const T& past(const Buf& c, std::size_t i) {
        count_past();
        one_ = c.get(i);
        return one_;
    }
public:
    // Whether reads now go past the cache.
    bool bypassing() const { return bypass_; }
    // Counts a read that went past the cache.
    void count_past() {
        ++misses;
        if (++window_misses_ >= 1024) [[unlikely]] {
            maybe_grow();
        }
    }
private:

    // Every 1024 misses: the end of a window. Grows while the hit rate is under target and
    // a bigger cache looks likely to help (ghosts hit, or the last doubling raised the hit
    // rate). True if the table moved.
    bool maybe_grow() {
        std::uint64_t reads = reads_counter ? *reads_counter : 0;
        if (reads < window_reads_at_) {   // the owner's stats were reset
            window_reads_at_ = 0;
        }
        auto now = std::chrono::steady_clock::now();
        std::uint64_t r = reads - window_reads_at_;
        double ns = r ? double(std::chrono::duration_cast<std::chrono::nanoseconds>(now - window_t0_).count()) / double(r) : 0;
        double rate = r ? 1.0 - double(window_misses_) / double(r) : 1.0;
        bool ghosts = window_ghosts_ * 8 >= window_misses_;
        bool timed = window_t0_ != std::chrono::steady_clock::time_point{};
        window_t0_ = now;
        window_reads_at_ = reads;
        window_misses_ = window_ghosts_ = 0;
        if (opt_.always_bypass) {
            return false;
        }
        if (probe_left_) {
            // a probe window just ended: note its time, then switch to the other way
            unsigned k = 2 * probe_rounds - probe_left_;
            probe_ns_[bypass_][k / 2] = ns;
            --probe_left_;
            if (probe_left_) {
                bypass_ = !bypass_;
                return false;
            }
            // keep the faster way: bypass only if its median beats the cache's by 5%
            double* b = probe_ns_[1];
            double* m = probe_ns_[0];
            std::sort(b, b + probe_rounds);
            std::sort(m, m + probe_rounds);
            bypass_ = b[probe_rounds / 2] < m[probe_rounds / 2] * 0.95;
            since_probe_ = 0;
            return false;
        }
        if (++since_probe_ >= 64 && timed && opt_.measure && (bypass_ || rate < 0.9)) {
            // probe: windows through the cache and past it, in turn
            probe_left_ = 2 * probe_rounds;
            bypass_ = false;
            settle_ = false;
            return false;
        }
        if (bypass_ || !timed) {
            return false;
        }
        if (settle_) {
            // the window right after a growth is spent filling the new slots: judge the
            // next one, so that warm-up isn't taken for improvement
            settle_ = false;
            return false;
        }
        bool improving = grew_from_ >= 0 && rate - grew_from_ >= 0.02;
        bool grow = rate < opt_.target && slots_ * 2 <= max_slots_ && (ghosts || improving || !tried_);
        if (grow) {
            tried_ = true;
            grew_from_ = rate;
        } else {
            grew_from_ = -1;
        }
        if (grow && double_size()) {
            settle_ = true;
            return true;
        }
        return false;
    }
};

} // namespace cstack

struct pinned_t {
    explicit pinned_t() = default;
};
inline constexpr pinned_t pinned{};

// A compressed LIFO stack; see the top of this file. References from top(), peek() and
// at() last until the next call on the stack; pointers from make(pinned, ...) and pin()
// last until their element is popped.
template <class T = void, class Codec = cstack::default_codec<T>>
class CompactStack {
public:
    using Buf = cstack::Blocks<T, Codec>;
    using Options = cstack::Options;
    using Stats = cstack::Stats;
    using value_type = T;
    static constexpr std::size_t block = Buf::block;

    // plain_blocks: full blocks kept plain below the one being filled (at least 1). Each
    // costs 4096 * sizeof(T) bytes and saves a decode when pops go that far down.
    CompactStack() : CompactStack(default_set()) {}
    explicit CompactStack(Options o, std::size_t plain_blocks = 1) : CompactStack(default_set(), o, plain_blocks) {}
    explicit CompactStack(StackSet& set, Options o = {}, std::size_t plain_blocks = 1)
        : buf_(set, Codec{}, std::max<std::size_t>(plain_blocks, 1)), cache_(set, o), set_(&set), scope_(set) {
        cache_.reads_counter = &reads_;
    }
    CompactStack(const CompactStack&) = delete;
    CompactStack& operator=(const CompactStack&) = delete;

    bool push(const T& v) { return buf_.push(v); }
    std::size_t size() const { return buf_.size(); }
    bool empty() const { return buf_.empty(); }

    // ---- Stack's API, typed --------------------------------------------------------
    // The same calls as topstack::Stack, for one element type. Stack hands out raw
    // pointers that last until a rewind; compressed elements can't be pointed into, so
    // here a pointer lasts only until the next call on this stack, and arrays are
    // reached by index (at, get). Elements are trivially copyable, so there are no
    // cleanups to run (Stack's add_cleanup and notes have no counterpart).
    struct Mark {
        std::size_t top_;
        const CompactStack* owner;
    };
    [[nodiscard]] Mark mark() const { return {size(), this}; }
    // For topstack::Scope: Scope a(cs); rewinds cs at its closing brace, like a Scope on a
    // Stack. The Scope marks scope_stack(), then scope_enter() saves cs's mark and leaves
    // a note there that rewinds cs to it when the Scope rewinds that Stack.
    Stack& scope_stack() { return scope_.get(); }
    void scope_enter() {
        scope_marks_.push_back(mark());
        try {
            scope_.get().add_cleanup(this, [](void* p) {
                auto* c = static_cast<CompactStack*>(p);
                Mark m = c->scope_marks_.back();
                c->scope_marks_.pop_back();
                c->rewind(m);
            });
        } catch (...) {
            scope_marks_.pop_back();
            throw;
        }
    }
    // A faster Scope on this stack alone, for a hot loop: auto s = cs.scope(); is the same
    // as BasicScope s(cs);. It marks and rewinds cs itself instead of the Stack above.
    [[nodiscard]] BasicScope<CompactStack> scope() { return BasicScope<CompactStack>(*this); }
    // Pops everything pushed since m was taken.
    void rewind(Mark m) {
        assert(m.owner == this && "CompactStack::rewind with another stack's mark");
        assert(m.top_ <= size() && "CompactStack::rewind past the top: the mark is stale");
        truncate(m.top_);
    }
    // Pushes a T built from args; the pointer (to the new top) lasts until the next call.
    template <class... Args>
    [[nodiscard]] MakeResult<T> try_make(Args&&... args) {
        if (!buf_.push(T(std::forward<Args>(args)...))) {
            return {nullptr, AllocError::CommitFailed};
        }
        return {buf_.wr_ - 1, AllocError::Ok};
    }
    template <class... Args>
    [[nodiscard]] T* make(Args&&... args) {
        return try_make(std::forward<Args>(args)...).ptr;
    }
    // ---- pinned elements: pointers like Stack's ---------------------------------------
    // make(pinned, args...) pushes like make, and pin(i) takes element i; either returns a
    // pointer that stays valid, and whose writes are kept, until the element is popped
    // (pop, free_top, truncate, rewind or clear), as Stack's pointers last until a rewind.
    // A pinned element is kept plain on the side (sizeof(T) + 16 bytes) and reads and
    // pops go there, so compressing the blocks around it never moves it. nullptr if out
    // of memory. Meant for a few long-lived elements, not for every push.
    template <class... Args>
    [[nodiscard]] T* make(pinned_t, Args&&... args) {
        if (!buf_.push(T(std::forward<Args>(args)...))) {
            return nullptr;
        }
        T* p = pin(size() - 1);
        if (!p) {
            truncate(size() - 1);
        }
        return p;
    }
    [[nodiscard]] T* pin(std::size_t i) {
        assert(i < size() && "CompactStack::pin past the end");
        if (i >= pin_lo_) {
            if (T* p = find_pin(i)) {
                return p;
            }
        }
        if (!values_) {
            values_.emplace(*set_);
            pins_.emplace(*set_);
        }
        T* p = values_->push(read(i));
        if (!p) {
            return nullptr;
        }
        if (!pins_->push(Pin{i, p})) {
            values_->truncate(values_->size() - 1);
            return nullptr;
        }
        Pin* b = pins_->begin();
        Pin* e = pins_->end();
        Pin* at = std::upper_bound(b, e - 1, i, [](std::size_t v, const Pin& x) { return v < x.i; });
        std::rotate(at, e - 1, e);    // keep pins sorted by index
        pin_lo_ = pins_->begin()->i;
        pin_end_ = pins_->end()[-1].i + 1;
        return p;
    }
    bool pinned_at(std::size_t i) const { return i >= pin_lo_ && find_pin(i); }
    std::size_t pin_count() const { return pins_ ? pins_->size() : 0; }

    // Pushes n elements, copies of values[0..n) or value-initialized; returns the index of
    // the first (read them with at or get), or npos if out of memory (then none are left).
    [[nodiscard]] std::size_t make_array(std::size_t n, const T* values = nullptr) {
        std::size_t first = size();
        bool ok;
        if (values) {
            ok = buf_.append(values, n);
        } else {
            ok = true;
            for (std::size_t k = 0; k < n && ok; ++k) {
                ok = buf_.push(T{});
            }
        }
        if (!ok) {
            truncate(first);
            return npos;
        }
        return first;
    }
    // Frees the top n elements if they start at index first (as Stack's free_top does
    // for the block at its top); false, and nothing freed, if they aren't the top.
    bool free_top(std::size_t first, std::size_t n = 1) {
        if (first > size() || size() - first != n) {
            return false;
        }
        truncate(first);
        return true;
    }
    // Bytes of elements on the stack, as if plain (Stack::used); memory_bytes() is what
    // they take compressed.
    std::size_t used() const { return size() * sizeof(T); }
    static constexpr std::size_t npos = std::size_t(-1);

    // The top element; the reference lasts until the next call on this stack.
    const T& top() {
        assert(!empty() && "CompactStack::top of an empty stack");
        ++reads_;
        if (buf_.wr_ > buf_.wr_end_ - block && size() != pin_end_) [[likely]] {   // the slot being written isn't empty
            return buf_.wr_[-1];
        }
        if (T* p = top_pin()) {
            return *p;
        }
        return *slow_top();
    }
    // Removes the top element and returns it.
    T pop() {
        assert(!empty() && "CompactStack::pop of an empty stack");
        ++reads_;
        if (buf_.wr_ > buf_.wr_end_ - block && size() != pin_end_) [[likely]] {
            --buf_.tail_n_;
            return *--buf_.wr_;
        }
        if (T* p = top_pin()) {
            T v = *p;
            truncate(size() - 1);
            return v;
        }
        T v = *slow_top();
        --buf_.tail_n_;
        buf_.set_writer();
        return v;
    }
    // Removes the top n elements.
    void pop(std::size_t n) {
        assert(n <= size() && "CompactStack::pop past the bottom");
        truncate(size() - n);
    }
    // depth 0 is the top.
    const T& peek(std::size_t depth) { return at(size() - 1 - depth); }
    // Element i counted from the bottom.
    const T& at(std::size_t i) {
        assert(i < size() && "CompactStack::at past the end");
        ++reads_;
        if (i >= pin_lo_) [[unlikely]] {
            if (T* p = find_pin(i)) {
                return *p;
            }
        }
        if (i >= buf_.flushed_) {
            return *buf_.plain(i - buf_.flushed_);
        }
        return cache_.at(buf_, i);
    }
    T get(std::size_t i) { return at(i); }

    void truncate(std::size_t n) {
        std::size_t was = buf_.flushed_;
        buf_.truncate(n);
        if (buf_.flushed_ < was) {
            ++refills_;
            cache_.drop_from(buf_.flushed_);
        }
        if (n < pin_end_) {
            unpin_from(n);
        }
    }
    void clear() {
        buf_.clear();
        cache_.clear();
        unpin_from(0);
    }
    // Calls f(const T&) with each element, bottom first (pinned ones as they are now).
    template <class F> void for_each(F&& f) const {
        if (!pin_count()) {
            buf_.for_each(f);
            return;
        }
        std::size_t k = 0;
        const Pin* pp = pins_->begin();
        const Pin* pe = pins_->end();
        buf_.for_each([&](const T& v) {
            if (pp != pe && pp->i == k) {
                f(*pp->p);
                ++pp;
            } else {
                f(v);
            }
            ++k;
        });
    }

    Stats stats() const { return {reads_, cache_.misses + refills_, cache_.ghost_hits, cache_.bytes(), reads_}; }
    void reset_stats() { reads_ = cache_.misses = cache_.ghost_hits = refills_ = 0; }
    std::uint64_t refills() const { return refills_; }
    std::size_t memory_bytes() const {
        return buf_.memory_bytes() + cache_.bytes() + cache_.meta_bytes() +
               (values_ ? values_->size() * sizeof(T) + pins_->size() * sizeof(Pin) : 0);
    }

private:
    struct Pin {
        std::size_t i;
        T* p;
    };
    Buf buf_;
    cstack::Cache<T, Codec> cache_;
    StackSet* set_;
    std::uint64_t reads_ = 0;
    std::uint64_t refills_ = 0;
    // Pinned elements, sorted by index, and their values (which never move: a GrowBuf).
    std::optional<GrowBuf<Pin>> pins_;
    std::optional<GrowBuf<T>> values_;
    std::size_t pin_lo_ = npos;     // the lowest pinned index; npos with none
    cstack::ScopeStack scope_;
    std::vector<Mark> scope_marks_;   // the marks of this stack's open Scopes, innermost last
    std::size_t pin_end_ = 0;       // the highest pinned index + 1; 0 with none

    T* find_pin(std::size_t i) const {
        const Pin* b = pins_->begin();
        const Pin* e = pins_->end();
        const Pin* f = std::lower_bound(b, e, i, [](const Pin& x, std::size_t v) { return x.i < v; });
        return f != e && f->i == i ? f->p : nullptr;
    }
    // The top's pin: the top is pinned only if it is the highest pin.
    T* top_pin() const { return size() == pin_end_ ? pins_->end()[-1].p : nullptr; }
    // Read element i past the pins.
    T read(std::size_t i) {
        if (i >= buf_.flushed_) {
            return *buf_.plain(i - buf_.flushed_);
        }
        return cache_.at(buf_, i);
    }
    // Drops the pins of elements from index n up (they were popped), and frees their values.
    void unpin_from(std::size_t n) {
        if (!pins_) {
            return;
        }
        Pin* b = pins_->begin();
        Pin* f = std::lower_bound(b, pins_->end(), n, [](const Pin& x, std::size_t v) { return x.i < v; });
        pins_->truncate(static_cast<std::size_t>(f - b));
        if (pins_->size() == 0) {
            values_->clear();
            pin_lo_ = npos;
            pin_end_ = 0;
            return;
        }
        T* hi = b->p;
        for (Pin* q = b; q != pins_->end(); ++q) {
            hi = std::max(hi, q->p);
        }
        values_->truncate(static_cast<std::size_t>(hi - values_->begin()) + 1);
        pin_lo_ = b->i;
        pin_end_ = pins_->end()[-1].i + 1;
    }

    // The top when the slot being written is empty: it is in the plain slot below, or
    // (the plain part being empty) in the newest encoded block, decoded back first.
    TOPSTACK_SLOW_PATH const T* slow_top() {
        if (buf_.tail_n_ == 0) {
            refill();
        }
        buf_.set_writer();
        return buf_.plain(buf_.tail_n_ - 1);
    }
    // The plain part is empty and blocks are encoded: decode the newest back into it.
    TOPSTACK_SLOW_PATH void refill() {
        buf_.truncate(buf_.flushed_ - 1);    // decodes the newest block into the plain part
        buf_.tail_n_ = buf_.size() - buf_.flushed_ + 1;   // put the last element back
        buf_.set_writer();
        ++refills_;
        cache_.drop_from(buf_.flushed_);
    }
};


// ==== CompactStack<>: no element type ==================================================
//
// CompactStack<> holds anything, like Stack: alloc(bytes, align), make<T>, make_array<T>,
// free_top, mark and rewind, with any mix of types and sizes. Each allocation is a record,
// and the stack keeps a small tag for every plain record (where it starts, its size, and
// for make_array the element size) beside the data, so the data itself is laid out as
// Stack lays it out. Pop and free_top read the tags, so a record can be dropped without
// knowing its type.
//
// When the plain part is full, the oldest records (about 8 KB of them) are encoded as a
// unit. The tags let the encoder group the unit's records by item size (an element of an
// array, or a whole small record) and store each 4- or 8-byte column of those items with
// DeltaPack, which is what CompactStack<T> does with a known type. Padding is only added
// inside the encoding (an item is padded up to a whole column), so it costs nothing in
// plain memory. Pops past the plain part decode the newest unit back.
//
// Reads below the plain part (peek, get, read) go to a cache of decoded units. A unit
// whose records all have the same layout can also be read one record at a time without
// decoding it, so the first read of a unit does that, and the unit is decoded into the
// cache when it's read a second time.
//
// Pointers from alloc and make last until the next call on the stack (the plain part can
// move when it is encoded), and are found again with offset_of / at_offset. A record has
// to be trivially copyable. An allocation can be up to 1 GB, aligned up to 4096.

namespace cstack {

namespace rec {
    using U64 = std::uint64_t;
    inline constexpr std::size_t unit_bytes = std::size_t(8) << 10;    // bytes per unit, about
    inline constexpr std::size_t unit_max_records = 1024;
    inline constexpr std::size_t unit_over = 4096;   // a slot also takes units that run this far over
    inline constexpr std::size_t max_align = 4096;
    inline constexpr std::size_t max_bytes = std::size_t(1) << 30;

    struct Rec {                // a plain record: 16 bytes
        U64 start;              // byte offset
        std::uint32_t size;     // bytes (at most max_bytes)
        std::uint32_t item;     // bytes per element for make_array, else 0
        Rec() = default;
        Rec(U64 s, U64 z, U64 i)
            : start(s), size(static_cast<std::uint32_t>(z)), item(static_cast<std::uint32_t>(i)) {}
        U64 end() const { return start + size; }
    };
    struct Unit {       // an encoded unit
        U64 first_rec;  // index of its first record
        U64 start;      // byte offset where it begins (the end of the record before it)
        U64 blob;       // where its encoding starts in the blob
    };

    // The item size records of this layout are stored by.
    inline U64 item_of(U64 size, U64 item) {
        if (size == 0) {
            return 0;
        }
        if (item && size % item == 0) {
            return item;
        }
        if (size <= 64) {
            return size;
        }
        return size % 8 == 0 ? 8 : size % 4 == 0 ? 4 : 1;
    }

    // The plain records' tags: a GrowBuf that only ever grows, with its own count, so a
    // pop or a flush never hands memory back and a push is a compare and a store.
    class RecBuf {
    public:
        explicit RecBuf(StackSet& set) : b_(set) {}
        std::size_t size() const { return n_ - h_; }
        Rec* begin() { return b_.begin() + h_; }
        const Rec* begin() const { return b_.begin() + h_; }
        Rec& operator[](std::size_t i) { return b_[h_ + i]; }
        const Rec& operator[](std::size_t i) const { return b_[h_ + i]; }
        void truncate(std::size_t k) {
            assert(k <= size());
            n_ = h_ + k;
            if (k == 0) {
                n_ = h_ = 0;
            }
        }
        // Drops the oldest k: only moves the front, until the front is past half.
        void drop_front(std::size_t k) {
            assert(k <= size());
            h_ += k;
            if (h_ == n_) {
                h_ = n_ = 0;
            } else if (h_ > b_.size() / 2) {
                std::memmove(static_cast<void*>(b_.begin()), b_.begin() + h_, (n_ - h_) * sizeof(Rec));
                n_ -= h_;
                h_ = 0;
            }
        }
        Rec* push(const Rec& r) {
            if (n_ == b_.size()) [[unlikely]] {
                if (!more(1)) {
                    return nullptr;
                }
            }
            Rec* p = b_.begin() + n_++;
            *p = r;
            return p;
        }
        Rec* extend(std::size_t k) {
            if (n_ + k > b_.size() && !more(n_ + k - b_.size())) {
                return nullptr;
            }
            Rec* p = b_.begin() + n_;
            n_ += k;
            return p;
        }
        std::size_t capacity_bytes() const { return b_.size() * sizeof(Rec); }
    private:
        bool more(std::size_t at_least) {
            if (h_ > 0) {        // reuse the dropped front first
                std::memmove(static_cast<void*>(b_.begin()), b_.begin() + h_, (n_ - h_) * sizeof(Rec));
                n_ -= h_;
                h_ = 0;
                if (n_ + at_least <= b_.size()) {
                    return true;
                }
            }
            return b_.extend(std::max<std::size_t>(at_least, std::max<std::size_t>(b_.size(), 1024))) != nullptr;
        }
        GrowBuf<Rec> b_;
        std::size_t h_ = 0, n_ = 0;
    };

    inline void put32(unsigned char*& p, std::uint32_t v) { std::memcpy(p, &v, 4); p += 4; }
    inline void put64(unsigned char*& p, U64 v) { std::memcpy(p, &v, 8); p += 8; }
    inline std::uint32_t get32(const unsigned char*& p) { std::uint32_t v; std::memcpy(&v, p, 4); p += 4; return v; }
    inline U64 get64(const unsigned char*& p) { U64 v; std::memcpy(&v, p, 8); p += 8; return v; }

    // A column of any length: chunks of up to DeltaPack's block, each one's encoded
    // length first (u32 each), then the chunks.
    inline constexpr std::size_t chunk = 4096;
    inline std::size_t chunks(std::size_t n) { return (n + chunk - 1) / chunk; }
    template <class V> std::size_t col_bound(std::size_t n) {
        return chunks(n) * (4 + DeltaPack<V>::bound(chunk)) + 4;
    }
    template <class V> std::size_t pack_col(const V* in, std::size_t n, unsigned char* out) {
        std::size_t nc = chunks(n);
        unsigned char* p = out + 4 * nc;
        for (std::size_t c = 0; c < nc; ++c) {
            std::size_t m = std::min(chunk, n - c * chunk);
            std::size_t len = DeltaPack<V>{}.encode(in + c * chunk, m, p);
            std::uint32_t l32 = static_cast<std::uint32_t>(len);
            std::memcpy(out + 4 * c, &l32, 4);
            p += len;
        }
        return static_cast<std::size_t>(p - out);
    }
    template <class V> void unpack_col(const unsigned char* in, std::size_t n, V* out) {
        std::size_t nc = chunks(n);
        const unsigned char* p = in + 4 * nc;
        for (std::size_t c = 0; c < nc; ++c) {
            std::uint32_t len;
            std::memcpy(&len, in + 4 * c, 4);
            DeltaPack<V>{}.decode(p, len, std::min(chunk, n - c * chunk), out + c * chunk);
            p += len;
        }
    }
    template <class V> V col_get(const unsigned char* in, std::size_t n, std::size_t i) {
        std::size_t nc = chunks(n), c = i / chunk;
        const unsigned char* p = in + 4 * nc;
        for (std::size_t k = 0; k < c; ++k) {
            std::uint32_t len;
            std::memcpy(&len, in + 4 * k, 4);
            p += len;
        }
        std::uint32_t len;
        std::memcpy(&len, in + 4 * c, 4);
        return DeltaPack<V>{}.get_one(p, len, std::min(chunk, n - c * chunk), i % chunk);
    }

    // Unit layout:
    //   u32 records, u64 bytes (end - start), u8 flags (1 uniform, 2 raw)
    //   raw: the bytes as they are.
    //   uniform: u64 gap, size, item (every record the same: gap bytes, then size bytes)
    //   else: u32 length + DeltaPack<u64> of gaps, of sizes, of items (one per record)
    //   u8 groups; per group, in order of first use:
    //     u64 item bytes, u8 column width (4 or 8), u64 items, u16 columns,
    //     per column: u32 length + DeltaPack of the column (u32 or u64 values)
    // An item is item bytes from the record, padded with zeros up to whole columns.
    enum : unsigned char { uniform_flag = 1, raw_flag = 2 };

    struct Group {
        U64 ib = 0;             // item bytes
        unsigned cw = 8;        // column width
        U64 n = 0;              // items
        unsigned cols = 0;
        const unsigned char* col[64];    // each column's DeltaPack stream
        std::uint32_t len[64];
    };
    inline constexpr std::size_t max_groups = 16;
    inline constexpr unsigned max_cols = 64;   // items up to 256 bytes as columns; larger are split

    // Parsed header of a unit.
    struct View {
        std::uint32_t R = 0;
        U64 L = 0;
        unsigned char flags = 0;
        U64 gap = 0, size = 0, item = 0;        // uniform
        const unsigned char* meta[3] = {};      // gaps, sizes, items streams (not uniform)
        std::uint32_t meta_len[3] = {};
        const unsigned char* raw = nullptr;
        unsigned G = 0;
        Group g[max_groups];

        explicit View(const unsigned char* p) {
            R = get32(p);
            L = get64(p);
            flags = *p++;
            if (flags & raw_flag) {
                raw = p;
                return;
            }
            if (flags & uniform_flag) {
                gap = get64(p);
                size = get64(p);
                item = get64(p);
            } else {
                for (int k = 0; k < 3; ++k) {
                    meta_len[k] = get32(p);
                    meta[k] = p;
                    p += meta_len[k];
                }
            }
            G = *p++;
            for (unsigned k = 0; k < G; ++k) {
                Group& x = g[k];
                x.ib = get64(p);
                x.cw = *p++;
                x.n = get64(p);
                std::uint16_t c;
                std::memcpy(&c, p, 2);
                p += 2;
                x.cols = c;
                for (unsigned j = 0; j < x.cols; ++j) {
                    x.len[j] = get32(p);
                    x.col[j] = p;
                    p += x.len[j];
                }
            }
        }
        unsigned group_of(U64 ib) const {
            for (unsigned k = 0; k < G; ++k) {
                if (g[k].ib == ib) {
                    return k;
                }
            }
            return G;
        }
    };

    // Item column j of item bytes ib, column width cw: bytes [j * cw, min(ib, j * cw + cw)).
    inline unsigned cols_of(U64 ib, unsigned cw) { return static_cast<unsigned>((ib + cw - 1) / cw); }
    inline unsigned col_len(U64 ib, unsigned cw, unsigned j) {
        U64 from = U64(j) * cw;
        return static_cast<unsigned>(std::min<U64>(cw, ib - from));
    }
}  // namespace rec

struct RecordOptions {
    std::size_t plain_units = 16;                      // units kept plain below the newest (8 KB each)
    std::size_t max_cache_bytes = std::size_t(4) << 20;
    bool second_touch = true;                          // decode a unit only when read twice
};
}  // namespace cstack

template <>
class CompactStack<void, cstack::Records> {
    using U64 = std::uint64_t;
    using Rec = cstack::rec::Rec;
    using Unit = cstack::rec::Unit;

public:
    using Stats = cstack::Stats;
    static constexpr std::size_t npos = std::size_t(-1);

    using Options = cstack::RecordOptions;

    CompactStack() : CompactStack(default_set(), Options{}) {}
    explicit CompactStack(Options o) : CompactStack(default_set(), o) {}
    explicit CompactStack(StackSet& set, Options o = {})
        : opt_(o), plain_(set), recs_(set), units_(set), blob_(set), scratch_(set), cache_(set), scope_(set) {
        opt_.plain_units = std::max<std::size_t>(opt_.plain_units, 1);
        plain_limit_ = (opt_.plain_units + 1) * cstack::rec::unit_bytes;
        std::size_t cap = 2 * plain_limit_ + 2 * cstack::rec::max_align;
        buf_ = plain_.extend(cap);
        if (buf_) {
            buf_bytes_ = cap;
            set_base(0);
        }
        slot_bytes_ = sizeof(SlotHead) + cstack::rec::unit_bytes + cstack::rec::unit_over + cstack::rec::unit_max_records * 4;
        slot_bytes_ = (slot_bytes_ + 63) & ~std::size_t(63);
        max_slots_ = std::max<std::size_t>(1, std::min<std::size_t>(opt_.max_cache_bytes / slot_bytes_, 4096));
        std::fill(std::begin(where_), std::end(where_), 0xffff);
        std::fill(std::begin(ghost_), std::end(ghost_), ~U64(0));
    }
    CompactStack(const CompactStack&) = delete;
    CompactStack& operator=(const CompactStack&) = delete;

    // ---- Stack's API -------------------------------------------------------------------
    struct Mark {
        U64 top_;
        U64 records_;
        const CompactStack* owner;
    };
    [[nodiscard]] Mark mark() const { return {top_, records(), this}; }
    // For topstack::Scope: Scope a(cs); rewinds cs at its closing brace, like a Scope on a
    // Stack. The Scope marks scope_stack(), then scope_enter() saves cs's mark and leaves
    // a note there that rewinds cs to it when the Scope rewinds that Stack.
    Stack& scope_stack() { return scope_.get(); }
    void scope_enter() {
        scope_marks_.push_back(mark());
        try {
            scope_.get().add_cleanup(this, [](void* p) {
                auto* c = static_cast<CompactStack*>(p);
                Mark m = c->scope_marks_.back();
                c->scope_marks_.pop_back();
                c->rewind(m);
            });
        } catch (...) {
            scope_marks_.pop_back();
            throw;
        }
    }
    // A faster Scope on this stack alone, for a hot loop: auto s = cs.scope(); is the same
    // as BasicScope s(cs);. It marks and rewinds cs itself instead of the Stack above.
    [[nodiscard]] BasicScope<CompactStack> scope() { return BasicScope<CompactStack>(*this); }
    // Pops everything allocated since m was taken.
    void rewind(Mark m) {
        assert(m.owner == this && "CompactStack<>::rewind with another stack's mark");
        if (m.top_ > top_ || m.records_ > records()) {
            rule_violation("CompactStack<>::rewind past the top: the mark is stale");
        }
        set_top(m.top_, m.records_);
    }
    // Bytes in use, as Stack::used(): the offset of the top.
    std::size_t used() const { return top_; }
    std::size_t records() const { return unit_recs_ + recs_.size(); }
    bool empty() const { return records() == 0; }

    [[nodiscard]] AllocResult try_alloc(std::size_t bytes, std::size_t align = alignof(std::max_align_t)) {
        if (align == 0 || (align & (align - 1)) || align > cstack::rec::max_align) {
            return {nullptr, AllocError::InvalidAlignment};
        }
        void* p = alloc_rec(bytes, align, 0);
        return {p, p ? AllocError::Ok : AllocError::CommitFailed};
    }
    [[nodiscard]] void* alloc(std::size_t bytes, std::size_t align = alignof(std::max_align_t)) {
        return try_alloc(bytes, align).ptr;
    }
    template <class T, class... Args>
    [[nodiscard]] MakeResult<T> try_make(Args&&... args) {
        static_assert(std::is_trivially_copyable_v<T>, "CompactStack<> holds trivially copyable records");
        void* p = alloc_rec(sizeof(T), alignof(T), sizeof(T));
        if (!p) {
            return {nullptr, AllocError::CommitFailed};
        }
        return {::new (p) T(std::forward<Args>(args)...), AllocError::Ok};
    }
    template <class T, class... Args>
    [[nodiscard]] T* make(Args&&... args) {
        return try_make<T>(std::forward<Args>(args)...).ptr;
    }
    // n elements in one record, copies of values[0..n) or value-initialized.
    template <class T>
    [[nodiscard]] T* make_array(std::size_t n, const T* values = nullptr) {
        static_assert(std::is_trivially_copyable_v<T>, "CompactStack<> holds trivially copyable records");
        if (n > cstack::rec::max_bytes / sizeof(T)) {
            return nullptr;
        }
        T* p = static_cast<T*>(alloc_rec(n * sizeof(T), alignof(T), sizeof(T)));
        if (!p) {
            return nullptr;
        }
        if (values) {
            std::memcpy(static_cast<void*>(p), values, n * sizeof(T));
        } else {
            for (std::size_t k = 0; k < n; ++k) {
                ::new (p + k) T();
            }
        }
        return p;
    }
    // Frees [p, top) if p (from the latest calls) is in the plain part, as Stack's
    // free_top does; false, and nothing freed, otherwise.
    bool free_top(const void* p, std::size_t bytes) {
        auto a = static_cast<const unsigned char*>(p);
        if (!buf_ || a < phys0_ || a > phys0_ + (top_ - base_)) {
            return false;
        }
        U64 off = base_ + static_cast<U64>(a - phys0_);
        if (off + bytes != top_) {
            return false;
        }
        set_top(off, npos);
        return true;
    }

    // ---- typed helpers -----------------------------------------------------------------
    template <class T> bool push(const T& v) { return make<T>(v) != nullptr; }
    // Drops the top record.
    void pop_record() {
        assert(!empty() && "CompactStack<>::pop_record on an empty stack");
        if (recs_.size() == 0) [[unlikely]] {
            refill_top();
        }
        Rec& r = recs_[recs_.size() - 1];
        top_ = r.start;
        recs_.truncate(recs_.size() - 1);
    }
    // A copy of the top record's first sizeof(T) bytes, then drops the record.
    template <class T> T pop() {
        assert(!empty() && "CompactStack<>::pop on an empty stack");
        if (recs_.size() == 0) [[unlikely]] {
            refill_top();
        }
        ++stats_.reads;
        std::size_t n = recs_.size() - 1;
        const Rec r = recs_[n];
        assert(r.size >= sizeof(T) && "CompactStack<>::pop<T>: the record is smaller than T");
        T v;
        std::memcpy(static_cast<void*>(&v), phys0_ + (r.start - base_), sizeof(T));
        top_ = r.start;
        recs_.truncate(n);
        return v;
    }
    template <class T> T top() const { return peek<T>(0); }
    // The record depth below the top (0 is the top), its first sizeof(T) bytes.
    template <class T> T peek(std::size_t depth) const {
        assert(depth < records() && "CompactStack<>::peek past the bottom");
        U64 i = records() - 1 - depth;
        ++const_cast<CompactStack*>(this)->stats_.reads;
        T v;
        if (i >= unit_recs_) [[likely]] {
            const Rec& r = recs_[i - unit_recs_];
            assert(r.size >= sizeof(T) && "CompactStack<>::peek<T>: the record is smaller than T");
            std::memcpy(static_cast<void*>(&v), phys0_ + (r.start - base_), sizeof(T));
        } else {
            const_cast<CompactStack*>(this)->read_record(i, &v, sizeof(T));
        }
        return v;
    }
    // Size in bytes of record i (0 is the oldest).
    std::size_t record_size(std::size_t i) const;
    // Copies bytes [off, off + n) into dst, wherever they are.
    void read(std::size_t off, void* dst, std::size_t n) const {
        const_cast<CompactStack*>(this)->read_bytes(off, static_cast<unsigned char*>(dst), n);
    }
    template <class T> T get(std::size_t off) const {
        T v;
        read(off, &v, sizeof(T));
        return v;
    }
    // The offset of a pointer from the latest calls, and the pointer to an offset in the
    // plain part (nullptr if it has been encoded).
    std::size_t offset_of(const void* p) const {
        return base_ + static_cast<std::size_t>(static_cast<const unsigned char*>(p) - phys0_);
    }
    void* at_offset(std::size_t off) {
        return off >= base_ && off <= top_ ? phys0_ + (off - base_) : nullptr;
    }

    void clear() { set_top(0, 0); }

    // ---- statistics --------------------------------------------------------------------
    Stats stats() const { return stats_; }
    void reset_stats() { stats_ = {}; stats_.bytes = slots_ * slot_bytes_; }
    // Encoded units, their index, the plain part with its tags, and the cache.
    std::size_t memory_bytes() const {
        return blob_.size() + units_.size() * sizeof(Unit) + buf_bytes_ + recs_.capacity_bytes() +
               slots_ * slot_bytes_;
    }
    std::size_t units() const { return units_.size(); }

private:
    Options opt_;
    GrowBuf<unsigned char> plain_;
    cstack::rec::RecBuf recs_;     // tags of the plain records, oldest first
    GrowBuf<Unit> units_;
    GrowBuf<unsigned char> blob_;
    GrowBuf<U64> scratch_;
    // encode_unit: each record's group (0xFF: none) and item count. Kept in the object, not
    // on the heap, so a fail() that jumps over the stack leaves nothing behind.
    std::uint8_t gid_[cstack::rec::unit_max_records];
    std::uint32_t cnt_[cstack::rec::unit_max_records];
    U64 uni_stride_ = 0, uni_base_ = 0;
    U64* trans_ = nullptr;              // encode_unit: room for every column of a group at once
    struct WidthMemo { U64 ib = 0; unsigned cw = 8; unsigned left = 0; };
    WidthMemo width_memo_[64] = {};  // encode_unit: the column width that won per item size // encode_unit: a uniform unit's record stride and first start
    GrowBuf<unsigned char> cache_;
    unsigned char* buf_ = nullptr;
    std::size_t buf_bytes_ = 0;
    unsigned char* phys0_ = nullptr;   // where offset base_ is in buf_
    std::size_t cap_ = 0;              // bytes the plain part may use from phys0_: the lesser of
                                       // plain_limit_ and the room to the end of buf_
    std::size_t plain_limit_ = 0;      // most bytes the plain part holds before a flush
    U64 base_ = 0;                     // offset of the plain part (the end of the last unit)
    U64 top_ = 0;
    U64 unit_recs_ = 0;                // records in units (index of the first plain record)
    std::size_t hint_ = 0;             // last unit looked up
    Stats stats_{};

    struct SlotHead {
        U64 unit;
        U64 L;
        U64 start;
        U64 gap, size;
        U64 used;
        std::uint32_t R;
        std::uint32_t uniform;
    };
    std::size_t slot_bytes_ = 0;
    std::size_t max_slots_ = 0;
    std::size_t slots_ = 0;
    U64 clock_ = 0;
    std::uint16_t where_[8192];        // unit & 8191 -> slot
    U64 ghost_[1024];                  // units read once, for second touch

    // Puts offset b at the front of the buffer (keeping its place within max_align).
    // Only for when the plain part is empty, or after moving its bytes there.
    void set_base(U64 b) {
        base_ = b;
        phys0_ = buf_ + (b % cstack::rec::max_align);
        update_cap();
    }
    void update_cap() {
        cap_ = std::min<std::size_t>(plain_limit_, buf_bytes_ - static_cast<std::size_t>(phys0_ - buf_));
    }
    // Moves the plain bytes back to the front of the buffer: needed once per buffer's
    // worth of flushes, since a flush only slides the front forward.
    void compact() {
        unsigned char* to = buf_ + (base_ % cstack::rec::max_align);
        if (to != phys0_) {
            std::memmove(to, phys0_, static_cast<std::size_t>(top_ - base_));
            phys0_ = to;
        }
        update_cap();
    }

    // ---- the plain part ----------------------------------------------------------------
    TOPSTACK_HOT_INLINE void* alloc_rec(std::size_t bytes, std::size_t align, std::size_t item) {
        U64 start = (top_ + align - 1) & ~U64(align - 1);
        U64 end = start + bytes;
        if (end - base_ > cap_ || bytes > cstack::rec::max_bytes) [[unlikely]] {
            return alloc_slow(bytes, align, item);
        }
        Rec* r = recs_.push(Rec{start, bytes, item});
        if (!r) [[unlikely]] {
            return nullptr;
        }
        if (start != top_) {
            std::memset(phys0_ + (top_ - base_), 0, start - top_);
        }
        top_ = end;
        return phys0_ + (start - base_);
    }
    TOPSTACK_SLOW_PATH void* alloc_slow(std::size_t bytes, std::size_t align, std::size_t item) {
        if (!buf_ || bytes > cstack::rec::max_bytes) {
            return nullptr;
        }
        auto need = [&] {
            U64 start = (top_ + align - 1) & ~U64(align - 1);
            return start + bytes - base_;
        };
        while (need() > plain_limit_ && recs_.size() > 0) {
            if (!flush_unit()) {
                return nullptr;
            }
        }
        if (need() > cap_ && !make_room(need())) {
            return nullptr;
        }
        return alloc_rec(bytes, align, item);
    }
    // Lets the plain part hold need bytes: raises the limit for a record bigger than it,
    // moves the bytes to the front, and grows the buffer if that isn't enough.
    bool make_room(U64 need) {
        if (need > plain_limit_) {
            plain_limit_ = static_cast<std::size_t>(need);
        }
        compact();
        if (need > cap_) {
            std::size_t want = 2 * plain_limit_ + 2 * cstack::rec::max_align;
            std::size_t more = want > buf_bytes_ ? want - buf_bytes_ : static_cast<std::size_t>(need - cap_);
            if (!plain_.extend(more)) {
                return false;
            }
            buf_bytes_ += more;
            update_cap();
        }
        return need <= cap_;
    }

    // Encodes the oldest plain records (about unit_bytes of them) as a unit.
    TOPSTACK_SLOW_PATH bool flush_unit() {
        const Rec* r = recs_.begin();
        std::size_t n = recs_.size();
        std::size_t k = 0;
        while (k < n && k < cstack::rec::unit_max_records) {
            ++k;
            if (r[k - 1].end() - base_ >= cstack::rec::unit_bytes) {
                break;
            }
        }
        U64 end = r[k - 1].end();
        std::size_t at = blob_.size();
        if (!encode_unit(r, k, end)) {
            blob_.truncate(at);
            return false;
        }
        if (!units_.push(Unit{unit_recs_, base_, at})) {
            blob_.truncate(at);
            return false;
        }
        // what stays plain stays where it is: the front slides forward
        phys0_ += end - base_;
        base_ = end;
        update_cap();
        recs_.drop_front(k);
        unit_recs_ += k;
        return true;
    }

    // Pops the stack back to offset t, keeping at most keep records (npos: as many as
    // end at or below t): drops records from the top, decoding units back as needed.
    void set_top(U64 t, U64 keep) {
        if (t > top_) {
            rule_violation("CompactStack<>: free above the top");
        }
        for (;;) {
            std::size_t n = recs_.size();
            while (n > 0) {
                const Rec& c = recs_[n - 1];
                if (unit_recs_ + n > keep || c.start > t || (c.start == t && c.size > 0)) {
                    --n;
                } else {
                    break;
                }
            }
            if (n > 0 && recs_[n - 1].end() > t) {   // t cuts into a record: shorten it
                Rec& c = recs_[n - 1];
                c.size = t - c.start;
                if (c.item && c.size % c.item) {
                    c.item = 0;
                }
            }
            recs_.truncate(n);
            if (units_.size() == 0 || (n > 0 && t >= base_) ||
                (n == 0 && t >= base_ && (keep == npos || unit_recs_ <= keep))) {
                top_ = t;
                return;
            }
            const Unit& u = units_[units_.size() - 1];
            bool all = keep == npos ? u.start > t : (u.first_rec >= keep && u.start >= t);
            if (all) {
                drop_last_unit();
            } else {
                refill_last_unit();
            }
        }
    }
    void drop_last_unit() {
        std::size_t j = units_.size() - 1;
        const Unit u = units_[j];
        forget_slot(j);
        blob_.truncate(u.blob);
        units_.truncate(j);
        unit_recs_ = u.first_rec;
        set_base(u.start);
        top_ = u.start;
    }
    // The plain part has no records: decode the newest unit into it.
    TOPSTACK_SLOW_PATH void refill_top() {
        if (units_.size() == 0) {
            rule_violation("CompactStack<>: pop on an empty stack");
        }
        refill_last_unit();
    }
    void refill_last_unit() {
        std::size_t j = units_.size() - 1;
        const Unit u = units_[j];
        cstack::rec::View v(blob_.begin() + u.blob);
        set_base(u.start);
        if (v.L > cap_ && !make_room(v.L)) {
            rule_violation("CompactStack<>: out of memory to decode records back");
        }
        recs_.truncate(0);
        Rec* out = recs_.extend(v.R);
        if (!out && v.R) {
            rule_violation("CompactStack<>: out of memory to decode records back");
        }
        decode_unit(v, u.start, phys0_, out);
        ++stats_.misses;
        forget_slot(j);
        blob_.truncate(u.blob);
        units_.truncate(j);
        unit_recs_ = u.first_rec;
        top_ = u.start + v.L;
    }

    // ---- encoding ----------------------------------------------------------------------
    U64* scratch(std::size_t words) {
        if (scratch_.size() < words && !scratch_.extend(words - scratch_.size())) {
            return nullptr;
        }
        return scratch_.begin();
    }

    bool encode_unit(const Rec* r, std::size_t k, U64 end) {
        using namespace cstack::rec;
        const U64 start = base_;
        const U64 L = end - start;
        const unsigned char* src = phys0_;     // offset start
        // gaps, sizes, items; uniform?
        bool uniform = true;
        U64 prev = start;
        U64 gap0 = r[0].start - start;
        for (std::size_t i = 0; i < k; ++i) {
            U64 g = r[i].start - prev;
            prev = r[i].end();
            if (g != gap0 || r[i].size != r[0].size || r[i].item != r[0].item) {
                uniform = false;
            }
        }
        // groups by item size, each record's group and item count worked out once
        struct G { U64 ib; U64 n; };
        G gs[max_groups];
        unsigned ng = 0;
        bool raw = false;
        if (uniform) {
            U64 ib = item_of(r[0].size, r[0].item);
            if (ib) {
                gs[ng++] = {ib, U64(k) * (r[0].size / ib)};
            }
        } else {
            assert(k <= cstack::rec::unit_max_records);
            U64 last_size = ~U64(0), last_item = ~U64(0);
            std::uint8_t last_g = 0xFF;
            std::uint32_t last_c = 0;
            for (std::size_t i = 0; i < k; ++i) {
                if (r[i].size != last_size || r[i].item != last_item) {
                    last_size = r[i].size;
                    last_item = r[i].item;
                    U64 ib = item_of(last_size, last_item);
                    if (ib == 0) {
                        last_g = 0xFF;
                        last_c = 0;
                    } else {
                        unsigned g = 0;
                        while (g < ng && gs[g].ib != ib) {
                            ++g;
                        }
                        if (g == ng) {
                            if (ng == max_groups) {
                                raw = true;
                                break;
                            }
                            gs[ng++] = {ib, 0};
                        }
                        last_g = static_cast<std::uint8_t>(g);
                        last_c = static_cast<std::uint32_t>(last_size / ib);
                    }
                }
                gid_[i] = last_g;
                cnt_[i] = last_c;
                if (last_g != 0xFF) {
                    gs[last_g].n += last_c;
                }
            }
        }
        uni_stride_ = uniform ? gap0 + r[0].size : 0;
        uni_base_ = uniform ? r[0].start - start : 0;
        // bound
        std::size_t bound = 64;
        if (!uniform) {
            bound += 3 * (4 + col_bound<U64>(k));
        }
        std::size_t most_n = 0;
        for (unsigned g = 0; g < ng; ++g) {
            unsigned cols = cols_of(gs[g].ib, gs[g].ib % 8 ? 4 : 8);
            if (cols_of(gs[g].ib, 4) > max_cols) {
                raw = true;
            }
            bound += 32 + cols * (4 + col_bound<U64>(gs[g].n)) +
                     cols_of(gs[g].ib, 4) * (4 + col_bound<std::uint32_t>(gs[g].n));
            most_n = std::max<std::size_t>(most_n, gs[g].n);
        }
        if (raw) {
            return encode_raw(k, L);
        }
        std::size_t at = blob_.size();
        unsigned char* out = blob_.extend(bound);
        if (!out) {
            return false;
        }
        unsigned char* p = out;
        put32(p, static_cast<std::uint32_t>(k));
        put64(p, L);
        *p++ = uniform ? uniform_flag : 0;
        const std::size_t col_words = std::max<std::size_t>(k, most_n) * 2;
        U64* col = scratch(col_words + static_cast<std::size_t>(L / 8) + 16);
        trans_ = col ? col + col_words : nullptr;
        if (!col) {
            return false;
        }
        if (uniform) {
            put64(p, gap0);
            put64(p, r[0].size);
            put64(p, r[0].item);
        } else {
            for (int m = 0; m < 3; ++m) {
                U64 pv = start;
                for (std::size_t i = 0; i < k; ++i) {
                    col[i] = m == 0 ? r[i].start - pv : m == 1 ? r[i].size : r[i].item;
                    pv = r[i].end();
                }
                unsigned char* lenp = p;
                p += 4;
                std::size_t len = pack_col<U64>(col, k, p);
                put32(lenp, static_cast<std::uint32_t>(len));
                p += len;
            }
        }
        *p++ = static_cast<unsigned char>(ng);
        for (unsigned g = 0; g < ng; ++g) {
            const U64 ib = gs[g].ib;
            const std::size_t n = gs[g].n;
            // encode with 8-byte columns (when items are whole words) and with 4-byte
            // columns, one after the other, and keep the smaller
            unsigned char* head = p;
            p += 8 + 1 + 8 + 2;
            const std::size_t none = ~std::size_t(0);
            // the width that won for this item size lately is used again for a while,
            // so most units are encoded once
            WidthMemo& wm = width_memo_[(ib * 0x9E3779B97F4A7C15ull) >> 58];
            const bool reuse = wm.ib == ib && wm.left > 0;
            std::size_t widest = 0, s8 = none, s4 = none;
            unsigned char* p4 = p;
            if (reuse) {
                --wm.left;
                if (wm.cw == 8) {
                    s8 = encode_group(r, k, src, start, ib, 8, n, col, p, g, nullptr);
                } else {
                    s4 = encode_group(r, k, src, start, ib, 4, n, col, p, g, nullptr);
                }
            } else {
                s8 = ib % 8 == 0 ? encode_group(r, k, src, start, ib, 8, n, col, p, g, &widest) : none;
                p4 = s8 == none ? p : p + s8;
                // 4-byte columns too only when there are no 8-byte ones, or one of them
                // packed to more than half its size (two fields sharing a word usually do)
                bool try4 = cols_of(ib, 4) <= max_cols && (s8 == none || widest * 2 > n * 8);
                s4 = try4 ? encode_group(r, k, src, start, ib, 4, n, col, p4, g, nullptr) : none;
                wm = {ib, s8 <= s4 ? 8u : 4u, 31};
            }
            unsigned cw;
            if (s8 <= s4) {
                cw = 8;
                p += s8;
            } else {
                cw = 4;
                if (p4 != p) {
                    std::memmove(p, p4, s4);
                }
                p += s4;
            }
            put64(head, ib);
            *head++ = static_cast<unsigned char>(cw);
            put64(head, n);
            std::uint16_t cols = static_cast<std::uint16_t>(cols_of(ib, cw));
            std::memcpy(head, &cols, 2);
        }
        std::size_t used = static_cast<std::size_t>(p - out);
        if (used >= L + 64) {      // didn't pay: store the bytes as they are
            blob_.truncate(at);
            return encode_raw(k, L);
        }
        blob_.truncate(at + used);
        return true;
    }
    bool encode_raw(std::size_t k, U64 L) {
        using namespace cstack::rec;
        unsigned char* out = blob_.extend(4 + 8 + 1 + L);
        if (!out) {
            return false;
        }
        put32(out, static_cast<std::uint32_t>(k));
        put64(out, L);
        *out++ = raw_flag;
        std::memcpy(out, phys0_, L);
        // the tags: raw units keep them after the bytes
        unsigned char* t = blob_.extend(k * sizeof(Rec));
        if (!t) {
            return false;
        }
        std::memcpy(t, recs_.begin(), k * sizeof(Rec));
        return true;
    }
    // Encodes one group's columns into out; returns the bytes written.
    std::size_t encode_group(const Rec* r, std::size_t k, const unsigned char* src, U64 start, U64 ib, unsigned cw,
                             std::size_t n, U64* col, unsigned char* out, unsigned g, std::size_t* widest) const {
        using namespace cstack::rec;
        const unsigned cols = cols_of(ib, cw);
        std::size_t total = 0;
        const bool uni = uni_stride_ != 0;
        const std::size_t um = uni ? static_cast<std::size_t>(n / k) : 0;   // items per record
        if (uni && um == 1 && cols > 1 && ib % cw == 0 && trans_) {
            // one record at a time, every column at once: one pass over the bytes
            const unsigned char* q = src + uni_base_;
            if (cw == 8) {
                U64* tc = trans_;
                for (std::size_t i = 0; i < k; ++i, q += uni_stride_) {
                    for (unsigned j = 0; j < cols; ++j) {
                        std::memcpy(&tc[j * k + i], q + 8 * j, 8);
                    }
                }
            } else {
                auto* tc = reinterpret_cast<std::uint32_t*>(trans_);
                for (std::size_t i = 0; i < k; ++i, q += uni_stride_) {
                    for (unsigned j = 0; j < cols; ++j) {
                        std::memcpy(&tc[j * k + i], q + 4 * j, 4);
                    }
                }
            }
            for (unsigned j = 0; j < cols; ++j) {
                unsigned char* lenp = out + total;
                std::size_t lb = cw == 8
                    ? cstack::rec::pack_col<U64>(trans_ + j * k, k, lenp + 4)
                    : cstack::rec::pack_col<std::uint32_t>(reinterpret_cast<std::uint32_t*>(trans_) + j * k, k, lenp + 4);
                put32(lenp, static_cast<std::uint32_t>(lb));
                total += 4 + lb;
                if (widest) {
                    *widest = std::max(*widest, lb);
                }
            }
            return total;
        }
        for (unsigned j = 0; j < cols; ++j) {
            const unsigned len = col_len(ib, cw, j);
            std::size_t t = 0;
            if (uni && len == cw && ib == cw && uni_stride_ == ib * um &&
                reinterpret_cast<std::uintptr_t>(src + uni_base_) % cw == 0) {
                // records back to back, one whole-word column: pack it where it lies
                unsigned char* lenp0 = out + total;
                std::size_t lb = cw == 8
                    ? cstack::rec::pack_col<U64>(reinterpret_cast<const U64*>(src + uni_base_), n, lenp0 + 4)
                    : cstack::rec::pack_col<std::uint32_t>(reinterpret_cast<const std::uint32_t*>(src + uni_base_), n, lenp0 + 4);
                put32(lenp0, static_cast<std::uint32_t>(lb));
                total += 4 + lb;
                if (widest) {
                    *widest = std::max(*widest, lb);
                }
                continue;
            }
            if (uni) {
                const unsigned char* q0 = src + uni_base_ + U64(j) * cw;
                if (cw == 8) {
                    for (std::size_t i = 0; i < k; ++i, q0 += uni_stride_) {
                        const unsigned char* q = q0;
                        if (len == 8) {
                            for (std::size_t e = 0; e < um; ++e, q += ib) {
                                std::memcpy(&col[t++], q, 8);
                            }
                        } else {
                            for (std::size_t e = 0; e < um; ++e, q += ib) {
                                U64 v = 0;
                                std::memcpy(&v, q, len);
                                col[t++] = v;
                            }
                        }
                    }
                } else {
                    auto* c32 = reinterpret_cast<std::uint32_t*>(col);
                    for (std::size_t i = 0; i < k; ++i, q0 += uni_stride_) {
                        const unsigned char* q = q0;
                        for (std::size_t e = 0; e < um; ++e, q += ib) {
                            std::uint32_t v = 0;
                            if (len == 4) {
                                std::memcpy(&v, q, 4);
                            } else {
                                std::memcpy(&v, q, len);
                            }
                            c32[t++] = v;
                        }
                    }
                }
            } else if (cw == 8) {
                for (std::size_t i = 0; i < k; ++i) {
                    if (gid_[i] != g) {
                        continue;
                    }
                    const unsigned char* q = src + (r[i].start - start) + U64(j) * cw;
                    std::size_t m = cnt_[i];
                    if (len == 8) {
                        for (std::size_t e = 0; e < m; ++e, q += ib) {
                            std::memcpy(&col[t++], q, 8);
                        }
                    } else {
                        for (std::size_t e = 0; e < m; ++e, q += ib) {
                            U64 v = 0;
                            std::memcpy(&v, q, len);
                            col[t++] = v;
                        }
                    }
                }
            } else {
                auto* c32 = reinterpret_cast<std::uint32_t*>(col);
                for (std::size_t i = 0; i < k; ++i) {
                    if (gid_[i] != g) {
                        continue;
                    }
                    const unsigned char* q = src + (r[i].start - start) + U64(j) * cw;
                    std::size_t m = cnt_[i];
                    if (len == 4) {
                        for (std::size_t e = 0; e < m; ++e, q += ib) {
                            std::memcpy(&c32[t++], q, 4);
                        }
                    } else {
                        for (std::size_t e = 0; e < m; ++e, q += ib) {
                            std::uint32_t v = 0;
                            std::memcpy(&v, q, len);
                            c32[t++] = v;
                        }
                    }
                }
            }
            assert(t == n);
            unsigned char* lenp = out + total;
            std::size_t len_bytes = cw == 8
                ? cstack::rec::pack_col<U64>(col, n, lenp + 4)
                : cstack::rec::pack_col<std::uint32_t>(reinterpret_cast<std::uint32_t*>(col), n, lenp + 4);
            put32(lenp, static_cast<std::uint32_t>(len_bytes));
            total += 4 + len_bytes;
            if (widest) {
                *widest = std::max(*widest, len_bytes);
            }
        }
        return total;
    }

    // ---- decoding ----------------------------------------------------------------------
    // Writes the unit's bytes at dst (offset start) and, if out, its records' tags.
    void decode_unit(const cstack::rec::View& v, U64 start, unsigned char* dst, Rec* out) {
        using namespace cstack::rec;
        if (v.flags & raw_flag) {
            std::memcpy(dst, v.raw, v.L);
            if (out) {
                std::memcpy(static_cast<void*>(out), v.raw + v.L, v.R * sizeof(Rec));
            }
            return;
        }
        if ((v.flags & uniform_flag) && v.G == 1 && v.gap == 0 && v.g[0].cols == 1 &&
            v.g[0].cw == v.g[0].ib && v.size % v.g[0].ib == 0 &&
            reinterpret_cast<std::uintptr_t>(dst) % v.g[0].cw == 0) {
            // records back to back, one whole-word column: decode it where it goes
            if (v.g[0].cw == 8) {
                unpack_col<U64>(v.g[0].col[0], v.g[0].n, reinterpret_cast<U64*>(dst));
            } else {
                unpack_col<std::uint32_t>(v.g[0].col[0], v.g[0].n, reinterpret_cast<std::uint32_t*>(dst));
            }
            if (out) {
                U64 at = start;
                for (std::uint32_t i = 0; i < v.R; ++i, at += v.size) {
                    out[i] = Rec{at, v.size, v.item};
                }
            }
            return;
        }
        // decoded columns: for each group, cols * n values (u64 or u32) in scratch
        std::size_t words = (v.flags & uniform_flag) ? 0 : 3 * std::size_t(v.R);
        std::size_t gat[max_groups];
        for (unsigned g = 0; g < v.G; ++g) {
            gat[g] = words;
            words += v.g[g].cols * ((v.g[g].n * (v.g[g].cw / 4) + 1) / 2);
        }
        U64* s = scratch(words + 1);
        if (!s) {
            rule_violation("CompactStack<>: out of memory to decode records");
        }
        const U64* gaps = s;
        const U64* sizes = s + v.R;
        const U64* items = s + 2 * std::size_t(v.R);
        if (!(v.flags & uniform_flag)) {
            for (int m = 0; m < 3; ++m) {
                unpack_col<U64>(v.meta[m], v.R, s + m * std::size_t(v.R));
            }
        }
        for (unsigned g = 0; g < v.G; ++g) {
            const Group& x = v.g[g];
            std::size_t per = (x.n * (x.cw / 4) + 1) / 2;
            for (unsigned j = 0; j < x.cols; ++j) {
                U64* c = s + gat[g] + j * per;
                if (x.cw == 8) {
                    unpack_col<U64>(x.col[j], x.n, c);
                } else {
                    unpack_col<std::uint32_t>(x.col[j], x.n, reinterpret_cast<std::uint32_t*>(c));
                }
            }
        }
        if ((v.flags & uniform_flag) && v.G == 1) {
            // one kind of record: scatter column by column
            const Group& x = v.g[0];
            const U64 ib = x.ib, m = v.size / ib, stride = v.gap + v.size;
            std::size_t per = (x.n * (x.cw / 4) + 1) / 2;
            if (v.gap) {
                for (std::uint32_t i = 0; i < v.R; ++i) {
                    std::memset(dst + i * stride, 0, v.gap);
                }
            }
            for (unsigned j = 0; j < x.cols; ++j) {
                const unsigned len = col_len(ib, x.cw, j);
                unsigned char* q0 = dst + v.gap + U64(j) * x.cw;
                const U64* c = s + gat[0] + j * per;
                const auto* c32 = reinterpret_cast<const std::uint32_t*>(c);
                std::size_t t = 0;
                if (m == 1) {
                    if (x.cw == 8 && len == 8) {
                        for (std::uint32_t i = 0; i < v.R; ++i) std::memcpy(q0 + i * stride, c + i, 8);
                    } else if (x.cw == 4 && len == 4) {
                        for (std::uint32_t i = 0; i < v.R; ++i) std::memcpy(q0 + i * stride, c32 + i, 4);
                    } else if (x.cw == 8) {
                        for (std::uint32_t i = 0; i < v.R; ++i) std::memcpy(q0 + i * stride, c + i, len);
                    } else {
                        for (std::uint32_t i = 0; i < v.R; ++i) std::memcpy(q0 + i * stride, c32 + i, len);
                    }
                    continue;
                }
                for (std::uint32_t i = 0; i < v.R; ++i) {
                    unsigned char* q = q0 + i * stride;
                    for (U64 e = 0; e < m; ++e, ++t, q += ib) {
                        if (x.cw == 8) {
                            std::memcpy(q, c + t, len);
                        } else {
                            std::memcpy(q, c32 + t, len);
                        }
                    }
                }
            }
            if (out) {
                U64 at = start + v.gap;
                for (std::uint32_t i = 0; i < v.R; ++i, at += stride) {
                    out[i] = Rec{at, v.size, v.item};
                }
            }
            return;
        }
        std::size_t used[max_groups] = {};
        U64 cur = start;
        const bool uni = v.flags & uniform_flag;
        // each distinct (size, item) is worked out once: its group, item size and count
        U64 last_size = ~U64(0), last_item = ~U64(0), ib = 0, m = 0;
        unsigned g = 0;
        for (std::uint32_t i = 0; i < v.R; ++i) {
            U64 gap = uni ? v.gap : gaps[i];
            U64 size = uni ? v.size : sizes[i];
            U64 item = uni ? v.item : items[i];
            U64 rs = cur + gap;
            if (gap) {
                std::memset(dst + (cur - start), 0, gap);
            }
            if (out) {
                out[i] = Rec{rs, size, item};
            }
            if (size != last_size || item != last_item) [[unlikely]] {
                last_size = size;
                last_item = item;
                ib = item_of(size, item);
                if (ib) {
                    g = v.group_of(ib);
                    m = size / ib;
                }
            }
            if (ib) {
                const Group& x = v.g[g];
                std::size_t per = (x.n * (x.cw / 4) + 1) / 2;
                unsigned char* q = dst + (rs - start);
                std::size_t t0 = used[g];
                if (x.cw == 8 && ib == 8) {                    // one whole-word column
                    const U64* c = s + gat[g] + t0;
                    if (m == 1) {
                        std::memcpy(q, c, 8);
                    } else {
                        std::memcpy(q, c, m * 8);
                    }
                } else if (x.cw == 4 && ib == 4) {
                    const auto* c32 = reinterpret_cast<const std::uint32_t*>(s + gat[g]) + t0;
                    if (m == 1) {
                        std::memcpy(q, c32, 4);
                    } else {
                        std::memcpy(q, c32, m * 4);
                    }
                } else {
                    for (unsigned j = 0; j < x.cols; ++j) {
                        const unsigned len = col_len(ib, x.cw, j);
                        const U64* c = s + gat[g] + j * per;
                        unsigned char* qq = q + U64(j) * x.cw;
                        if (x.cw == 8) {
                            if (len == 8) {
                                for (std::size_t e = 0; e < m; ++e) {
                                    std::memcpy(qq + e * ib, c + t0 + e, 8);
                                }
                            } else {
                                for (std::size_t e = 0; e < m; ++e) {
                                    std::memcpy(qq + e * ib, c + t0 + e, len);
                                }
                            }
                        } else {
                            auto* c32 = reinterpret_cast<const std::uint32_t*>(c);
                            if (len == 4) {
                                for (std::size_t e = 0; e < m; ++e) {
                                    std::memcpy(qq + e * ib, c32 + t0 + e, 4);
                                }
                            } else {
                                for (std::size_t e = 0; e < m; ++e) {
                                    std::memcpy(qq + e * ib, c32 + t0 + e, len);
                                }
                            }
                        }
                    }
                }
                used[g] += m;
            }
            cur = rs + size;
        }
        assert(cur == start + v.L);
        (void)cur;
    }

    // ---- reads below the plain part -----------------------------------------------------
    std::size_t unit_of_record(U64 i) {
        std::size_t n = units_.size();
        const Unit* u = units_.begin();
        if (hint_ < n && u[hint_].first_rec <= i && (hint_ + 1 == n ? unit_recs_ : u[hint_ + 1].first_rec) > i) {
            return hint_;
        }
        std::size_t lo = 0, hi = n;   // last unit with first_rec <= i
        while (hi - lo > 1) {
            std::size_t mid = (lo + hi) / 2;
            if (u[mid].first_rec <= i) {
                lo = mid;
            } else {
                hi = mid;
            }
        }
        hint_ = lo;
        return lo;
    }
    std::size_t unit_of_offset(U64 off) const {
        std::size_t lo = 0, hi = units_.size();
        const Unit* u = units_.begin();
        while (hi - lo > 1) {
            std::size_t mid = (lo + hi) / 2;
            if (u[mid].start <= off) {
                lo = mid;
            } else {
                hi = mid;
            }
        }
        return lo;
    }
    U64 unit_end(std::size_t j) const { return j + 1 < units_.size() ? units_[j + 1].start : base_; }

    SlotHead* slot(std::size_t s) { return reinterpret_cast<SlotHead*>(cache_.begin() + s * slot_bytes_); }
    unsigned char* slot_data(SlotHead* h) { return reinterpret_cast<unsigned char*>(h + 1); }
    std::uint32_t* slot_starts(SlotHead* h) {
        return reinterpret_cast<std::uint32_t*>(slot_data(h) + cstack::rec::unit_bytes + cstack::rec::unit_over);
    }
    SlotHead* find_slot(std::size_t j) {
        std::uint16_t s = where_[j & 8191];
        if (s < slots_) {
            SlotHead* h = slot(s);
            if (h->unit == j) {
                return h;
            }
        }
        return nullptr;
    }
    void forget_slot(std::size_t j) {
        if (SlotHead* h = find_slot(j)) {
            h->unit = ~U64(0);
        }
    }
    // Decodes unit j into a cache slot; nullptr if it doesn't fit a slot.
    SlotHead* load_slot(std::size_t j) {
        const Unit u = units_[j];
        cstack::rec::View v(blob_.begin() + u.blob);
        if (v.L > cstack::rec::unit_bytes + cstack::rec::unit_over || v.R > cstack::rec::unit_max_records) {
            return nullptr;
        }
        std::size_t s;
        if (slots_ < max_slots_ && cache_.extend(slot_bytes_)) {
            s = slots_++;
            stats_.bytes = slots_ * slot_bytes_;
        } else if (slots_ == 0) {
            return nullptr;
        } else {
            s = 0;
            U64 least = ~U64(0);
            for (std::size_t k = 0; k < slots_; ++k) {
                SlotHead* h = slot(k);
                if (h->unit == ~U64(0)) {
                    s = k;
                    break;
                }
                if (h->used < least) {
                    least = h->used;
                    s = k;
                }
            }
        }
        SlotHead* h = slot(s);
        h->unit = j;
        h->L = v.L;
        h->start = u.start;
        h->R = v.R;
        h->uniform = (v.flags & cstack::rec::uniform_flag) != 0;
        h->gap = v.gap;
        h->size = v.size;
        decode_into_slot(v, u.start, h);
        where_[j & 8191] = static_cast<std::uint16_t>(s);
        return h;
    }
    void decode_into_slot(const cstack::rec::View& v, U64 start, SlotHead* h) {
        if (h->uniform || (v.flags & cstack::rec::raw_flag)) {
            decode_unit(v, start, slot_data(h), nullptr);
            if (v.flags & cstack::rec::raw_flag) {
                const Rec* t = reinterpret_cast<const Rec*>(v.raw + v.L);
                std::uint32_t* st = slot_starts(h);
                for (std::uint32_t i = 0; i < v.R; ++i) {
                    Rec x;
                    std::memcpy(static_cast<void*>(&x), t + i, sizeof(Rec));
                    st[i] = static_cast<std::uint32_t>(x.start - start);
                }
                h->uniform = 0;
            }
            return;
        }
        std::uint32_t* st = slot_starts(h);
        decode_unit_starts(v, start, slot_data(h), st);
    }
    void decode_unit_starts(const cstack::rec::View& v, U64 start, unsigned char* dst, std::uint32_t* st) {
        // decode the gaps and sizes to place each record, then the bytes
        decode_unit(v, start, dst, nullptr);
        U64* s = scratch(2 * std::size_t(v.R) + 1);
        cstack::rec::unpack_col<U64>(v.meta[0], v.R, s);
        cstack::rec::unpack_col<U64>(v.meta[1], v.R, s + v.R);
        U64 cur = 0;
        for (std::uint32_t i = 0; i < v.R; ++i) {
            U64 rs = cur + s[i];
            st[i] = static_cast<std::uint32_t>(rs);
            cur = rs + s[v.R + i];
        }
    }

    // Copies the first n bytes of record i (below the plain part) into dst.
    TOPSTACK_SLOW_PATH void read_record(U64 i, void* dst, std::size_t n) {
        std::size_t j = unit_of_record(i);
        U64 r = i - units_[j].first_rec;
        if (SlotHead* h = find_slot(j)) {
            h->used = ++clock_;
            std::size_t at = h->uniform ? static_cast<std::size_t>(h->gap + r * (h->gap + h->size))
                                        : slot_starts(h)[r];
            std::memcpy(dst, slot_data(h) + at, n);
            return;
        }
        ++stats_.misses;
        cstack::rec::View v(blob_.begin() + units_[j].blob);
        bool seen = ghost_[j & 1023] == j;
        if (!(v.flags & cstack::rec::raw_flag) && opt_.second_touch && !seen) {
            ghost_[j & 1023] = j;
            if (v.flags & cstack::rec::uniform_flag) {
                precise_read(v, r, static_cast<unsigned char*>(dst), n);
            } else {
                precise_read_mixed(v, r, static_cast<unsigned char*>(dst), n);
            }
            return;
        }
        if (seen) {
            ++stats_.ghost_hits;
        }
        SlotHead* h = load_slot(j);
        if (!h) {
            read_whole(j, r, static_cast<unsigned char*>(dst), n);
            return;
        }
        h->used = ++clock_;
        std::size_t at = h->uniform ? static_cast<std::size_t>(h->gap + r * (h->gap + h->size)) : slot_starts(h)[r];
        std::memcpy(dst, slot_data(h) + at, n);
    }
    // Record r of a uniform unit, without decoding the rest.
    void precise_read(const cstack::rec::View& v, U64 r, unsigned char* dst, std::size_t n) {
        using namespace cstack::rec;
        U64 ib = item_of(v.size, v.item);
        precise_items(v.g[0], ib, r * (v.size / ib), dst, n);
    }
    // Record r of a unit with mixed records: decodes only the sizes and item sizes, to find
    // which group holds r and where, then reads just its items.
    void precise_read_mixed(const cstack::rec::View& v, U64 r, unsigned char* dst, std::size_t n) {
        using namespace cstack::rec;
        if (n == 0) {
            return;
        }
        U64* s = scratch(2 * std::size_t(v.R) + 1);
        if (!s) {
            rule_violation("CompactStack<>: out of memory to read a record");
        }
        unpack_col<U64>(v.meta[1], v.R, s);
        unpack_col<U64>(v.meta[2], v.R, s + v.R);
        const U64 ib = item_of(s[r], s[v.R + r]);
        U64 t = 0, last_size = ~U64(0), last_item = ~U64(0), last_ib = 0;
        for (U64 i = 0; i < r; ++i) {
            if (s[i] != last_size || s[v.R + i] != last_item) {
                last_size = s[i];
                last_item = s[v.R + i];
                last_ib = item_of(last_size, last_item);
            }
            if (last_ib == ib) {
                t += last_size / ib;
            }
        }
        precise_items(v.g[v.group_of(ib)], ib, t, dst, n);
    }
    // The first n bytes of the items from item t on, of a group of item size ib.
    void precise_items(const cstack::rec::Group& x, U64 ib, U64 t0, unsigned char* dst, std::size_t n) {
        using namespace cstack::rec;
        std::size_t done = 0;
        for (U64 e = 0; done < n; ++e) {
            U64 t = t0 + e;
            for (unsigned j = 0; j < x.cols && done < n; ++j) {
                unsigned len = col_len(ib, x.cw, j);
                U64 val = x.cw == 8 ? col_get<U64>(x.col[j], x.n, t) : col_get<std::uint32_t>(x.col[j], x.n, t);
                std::size_t k = std::min<std::size_t>(len, n - done);
                std::memcpy(dst + done, &val, k);
                done += k;
            }
        }
    }
    // A unit too big for a slot (or no slot to be had): decode it whole into heap memory.
    void read_whole(std::size_t j, U64 r, unsigned char* dst, std::size_t n) {
        cstack::rec::View v(blob_.begin() + units_[j].blob);
        std::vector<unsigned char> d(v.L);
        std::vector<Rec> t(v.R);
        decode_unit(v, units_[j].start, d.data(), t.data());
        std::memcpy(dst, d.data() + (t[r].start - units_[j].start), n);
    }
    void read_bytes(U64 off, unsigned char* dst, std::size_t n) {
        while (n) {
            if (off >= base_) {
                std::memcpy(dst, phys0_ + (off - base_), n);
                return;
            }
            std::size_t j = unit_of_offset(off);
            U64 end = unit_end(j);
            std::size_t k = static_cast<std::size_t>(std::min<U64>(n, end - off));
            SlotHead* h = find_slot(j);
            if (!h) {
                h = load_slot(j);
            }
            if (h) {
                h->used = ++clock_;
                std::memcpy(dst, slot_data(h) + (off - h->start), k);
            } else {
                cstack::rec::View v(blob_.begin() + units_[j].blob);
                std::vector<unsigned char> d(v.L);
                decode_unit(v, units_[j].start, d.data(), nullptr);
                std::memcpy(dst, d.data() + (off - units_[j].start), k);
            }
            off += k;
            dst += k;
            n -= k;
        }
    }
    cstack::ScopeStack scope_;
    std::vector<Mark> scope_marks_;   // the marks of this stack's open Scopes, innermost last
};

inline std::size_t CompactStack<void, cstack::Records>::record_size(std::size_t i) const {
    assert(i < records());
    if (i >= unit_recs_) {
        return recs_[i - unit_recs_].size;
    }
    auto* self = const_cast<CompactStack*>(this);
    std::size_t j = self->unit_of_record(i);
    cstack::rec::View v(blob_.begin() + units_[j].blob);
    U64 r = i - units_[j].first_rec;
    if (v.flags & cstack::rec::uniform_flag) {
        return v.size;
    }
    if (v.flags & cstack::rec::raw_flag) {
        Rec x;
        std::memcpy(static_cast<void*>(&x), v.raw + v.L + r * sizeof(Rec), sizeof(Rec));
        return x.size;
    }
    return cstack::rec::col_get<U64>(v.meta[1], v.R, r);
}

} // namespace topstack
