#pragma once
#include <cstddef>
#include <cstdint>
#include <topstack/hash_map.hpp>
#include <topstack/heap_pool.hpp>

#ifndef TOPSTACK_STR_SPARE
#define TOPSTACK_STR_SPARE 1
#endif
#include <algorithm>
#include <charconv>
#include <compare>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <iosfwd>
#include <iterator>
#include <mutex>
#include <string_view>
#include <vector>

namespace topstack {

namespace detail::text {

using u32 = std::uint32_t;
using std::size_t;

constexpr unsigned class_of(size_t n) {
    if (n <= 128) return n ? unsigned((n+15)/16 - 1) : 0;
    if (n > 896) n = std::max(n - 64, size_t(897));
    const unsigned lg = 63u - unsigned(__builtin_clzll(n - 1));
    return 8 + (lg - 7) * 4 + unsigned((n - 1) >> (lg - 2)) - 4;
}

constexpr size_t class_size(unsigned c) {
    if (c < 8) return (c + 1) * 16;
    c -= 8;
    const size_t n = size_t(5 + c % 4) << (c / 4 + 5);
    return n < 1024 ? n : n + 64;
}

constexpr unsigned kClasses = class_of(size_t(1) << 36) + 1;
constexpr size_t kRegion = size_t(16) << 30;
constexpr size_t kTable = size_t(16) << 30;
constexpr size_t kBig = size_t(128) << 10;

struct Piece{ char* p; size_t n, cap, start; };
struct Tail { char* at; size_t left; };
struct Spine { Tail tail; u32 count, room; Piece piece[1]; };
constexpr size_t spine_bytes(u32 room) { return class_size(class_of(sizeof(Spine) + (room - 1) * sizeof(Piece))); }
constexpr u32 kMany = ~u32(0), kManyIn = kMany - 1;

struct Entry {
    u32 version;
    u32 n;

    union {char* p; Spine* s; };
    union {
        struct { u32 cap; char in[12]; };
        Tail end;
    };
    bool many() const { return n>= kManyIn; }
    Tail& tail() { return n == kMany ? end : s->tail; }
    const Tail& tail() const { return n == kMany ? end : s->tail; }
};
static_assert(sizeof(Entry) == 32);
constexpr size_t kPieceMax = size_t(3) << 29;          // no string grows past this and the room it then has: size() fits an int

TOPSTACK_HEAP_INLINE size_t last_n(const Entry& e) { return e.s->piece[e.s->count - 1].cap - e.tail().left; }
struct Id { std::uint64_t h; u32 id() const { return u32(h); } u32 version() const { return u32(h >> 32); } };

inline constinit Entry g_zero[1] = {{0, 0, {nullptr}, {{0, {}}}}};
inline constinit Entry* g_table = g_zero;
inline constinit size_t g_ids = 0, g_ids_ready = 0;
inline std::mutex g_text_lock;

struct FreeRun { FreeRun* next; };
constexpr size_t kGrow = 448;
constexpr size_t kSpare = size_t(TOPSTACK_STR_SPARE) << 20;
struct Lender { std::uint64_t h; u32 n, room; };
struct Text {
    char* bump = nullptr;
    char* ready = nullptr;
    char* end = nullptr;
    size_t step = size_t(256) << 10;
    u32 last_id = 0, free_id = 0, next_id = 0, end_id = 0;
    unsigned depth = 0;
    Id* own_mark = nullptr;
    Id* own_at = nullptr;
    Id* own_limit = nullptr;
    Id* own_first = nullptr;
    size_t own_room = 0;
    std::vector<Lender> lenders;
    size_t lender = 0, taken = 0, clean_at = 16384;
    size_t ahead = 0;
    size_t usual = 32;
    FreeRun* runs[kClasses] = {};
    Text* next = nullptr;
};

inline thread_local constinit Text* t_text = nullptr;
inline Text* g_left = nullptr;

[[noreturn]] __attribute__((noinline, cold)) inline void stop(const char* what) {
    std::fprintf(stderr, "topstack::Str: %s\n", what);
    std::abort();
}

inline void* reserve(size_t bytes) {
    void* m = ::mmap(nullptr, bytes, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    if (m == MAP_FAILED) stop("out of address space");
    return m;
}

inline void make_ready(void* p, size_t bytes) {
    if (::mprotect(p, bytes, PROT_READ | PROT_WRITE) != 0) stop("out of memory");
}

__attribute__((noinline)) inline Text* make_text() {
    struct Leave { ~Leave() {
        if (!t_text) return;
        std::lock_guard<std::mutex> g(g_text_lock);
        t_text->next = g_left; g_left = t_text; t_text = nullptr;
    } };
    static thread_local Leave leave;
    (void)leave;
    std::lock_guard<std::mutex> g(g_text_lock);
    if (g_table == g_zero) {
        Entry* t = static_cast<Entry*>(reserve(kTable));
        make_ready(t, size_t(64) << 10);
        g_ids = 1;                                 // 0 is the empty string
        g_ids_ready = (size_t(64) << 10) / sizeof(Entry);
        g_table = t;
    }
    if (g_left) { t_text = g_left; g_left = g_left->next; t_text->next = nullptr; }
    else t_text = new Text;
    return t_text;
}
TOPSTACK_HEAP_INLINE Text& mine() { return TOPSTACK_HEAP_LIKELY(t_text != nullptr) ? *t_text : *make_text(); }

__attribute__((noinline)) inline void more_room(Text& t, size_t bytes) {
    if (size_t(t.end - t.bump) < bytes || !t.bump) {
        if (bytes > kRegion) stop("a string too long");
        t.bump = t.ready = static_cast<char*>(reserve(kRegion));
        t.end = t.bump + kRegion;
    }
    const size_t need = size_t(t.bump + bytes - t.ready);
    size_t step = (std::max(need, t.step) + 65535) & ~size_t(65535);
    if (t.step < (size_t(64) << 20)) t.step *= 2;
    step = std::min(step, size_t(t.end - t.ready));
    make_ready(t.ready, step);
    t.ready += step;
}

__attribute__((noinline)) inline void forget_ended(Text& t) {
    size_t w = 0;
    t.ahead = 0;
    for (size_t i = t.lender; i < t.lenders.size(); ++i)
        if (g_table[u32(t.lenders[i].h)].version == u32(t.lenders[i].h >> 32)) { t.ahead += t.lenders[i].room; t.lenders[w++] = t.lenders[i]; }
    t.lenders.resize(w);
    t.lender = 0;
    t.clean_at = std::max(size_t(16384), w * 2);
}

__attribute__((noinline)) inline char* borrow(Text& t, size_t want, size_t least, size_t& got) {
    for (int tries = 0; tries < 4; ++tries) {
        if (t.lender == t.lenders.size() || t.ahead <= std::max(kSpare, t.taken / 8)) return nullptr;
        const Lender d = t.lenders[t.lender++];
        t.ahead -= d.room;
        Entry& e = g_table[u32(d.h)];
        if (e.version != u32(d.h >> 32) || (!e.many() && e.p == e.in)) continue;
        Piece* q = e.many() ? &e.s->piece[e.s->count - 1] : nullptr;
        const size_t cap = q ? q->cap : e.cap, n = q ? last_n(e) : e.n, len = q ? q->start + n : n;
        if (u32(len) != d.n) { t.lenders.push_back({d.h, u32(len), d.room}); t.ahead += d.room; continue; }   // it grew since: look again later
        if (len < t.usual / 2) t.usual -= t.usual / 64;
        const size_t used = (n + 15) & ~size_t(15), room = std::min(want, cap - used);
        if (room < least) continue;
        unsigned c = class_of(room);
        if (class_size(c) > room) --c;
        got = class_size(c);
        if (q) { q->cap -= got; e.tail().left -= got; } else e.cap -= u32(got);
        if (cap - got - used >= 64) { t.lenders.push_back({d.h, d.n, u32(cap - got - used)}); t.ahead += cap - got - used; }
        return (q ? q->p : e.p) + cap - got;
    }
    return nullptr;
}

TOPSTACK_HEAP_INLINE char* take(Text& t, unsigned c) {
    if (FreeRun* r = t.runs[c]) { t.runs[c] = r->next; return reinterpret_cast<char*>(r); }
    const size_t bytes = class_size(c);
    if (TOPSTACK_HEAP_UNLIKELY(size_t(t.ready - t.bump) < bytes)) more_room(t, bytes);
    char* p = t.bump;
    t.bump += bytes;
    t.taken += bytes;
    return p;
}

TOPSTACK_HEAP_INLINE void give_run(Text& t, char* p, size_t cap) {      // cap: the size of a class
    if (p + cap == t.bump) { t.bump = p; t.taken -= std::min(t.taken, cap); return; }
    if (TOPSTACK_HEAP_UNLIKELY(cap >= kBig)) {
        char* a = reinterpret_cast<char*>((reinterpret_cast<std::uintptr_t>(p) + sizeof(FreeRun) + 4095) & ~std::uintptr_t(4095));
        char* b = reinterpret_cast<char*>(reinterpret_cast<std::uintptr_t>(p + cap) & ~std::uintptr_t(4095));
        if (a < b) ::madvise(a, size_t(b - a), MADV_DONTNEED);
    }
    auto* r = ::new (static_cast<void*>(p)) FreeRun;
    const unsigned c = class_of(cap);
    r->next = t.runs[c];
    t.runs[c] = r;
}

TOPSTACK_HEAP_INLINE void give(Text& t, char* p, size_t cap) {
    if (TOPSTACK_HEAP_LIKELY(class_size(class_of(cap)) == cap)) { give_run(t, p, cap); return; }
    while (cap) {
        unsigned c = class_of(cap);
        if (class_size(c) > cap) --c;
        give_run(t, p, class_size(c));
        p += class_size(c);
        cap -= class_size(c);
    }
}

__attribute__((noinline)) inline void more_ids(Text& t) {
    std::lock_guard<std::mutex> g(g_text_lock);
    const size_t n = 1024;
    if (g_ids + n > g_ids_ready) {
        const size_t grow = std::min(std::max(g_ids_ready, size_t(2048)), size_t(1) << 20);
        if (g_ids_ready + grow > kTable / sizeof(Entry)) stop("too many strings");
        make_ready(g_table + g_ids_ready, grow * sizeof(Entry));
        g_ids_ready += grow;
    }
    t.next_id = u32(g_ids);
    g_ids += n;
    t.end_id = u32(g_ids);
}

TOPSTACK_HEAP_INLINE u32 take_id(Text& t) {
    if (const u32 id = t.last_id; TOPSTACK_HEAP_LIKELY(id != 0)) { t.last_id = 0; return id; }
    if (const u32 id = t.free_id) { t.free_id = g_table[id].n; return id; }
    if (TOPSTACK_HEAP_UNLIKELY(t.next_id == t.end_id)) more_ids(t);
    const u32 id = t.next_id++;
    g_table[id].version = 1;
    return id;
}

__attribute__((noinline)) inline void give_pieces(Text& t, Entry& e) {
    Spine* s = e.s;
    for (u32 i = s->count; i-- > 0;) if (s->piece[i].p != e.in) give(t, s->piece[i].p, s->piece[i].cap);
    give(t, reinterpret_cast<char*>(s), spine_bytes(s->room));
}

TOPSTACK_HEAP_INLINE void end_string(Text& t, u32 id) {
    Entry& e = g_table[id];
    if (TOPSTACK_HEAP_UNLIKELY(e.many())) give_pieces(t, e);
    else if (e.p != e.in && e.p) give(t, e.p, e.cap);
    if (TOPSTACK_HEAP_UNLIKELY(++e.version == 0)) return;      // out of versions: never used again
    if (const u32 o = t.last_id) { g_table[o].n = t.free_id; t.free_id = o; }
    t.last_id = id;
}

// What a Scope that owns strings has: destroyed with it, and the strings then.
struct Frame {
    size_t outer_mark;
    unsigned outer_depth;
    Frame() {
        Text& t = mine();
        outer_mark = size_t(t.own_mark - t.own_first);
        outer_depth = t.depth;
        t.own_mark = t.own_at;
        t.depth = heap_hook::depth;
    }
    ~Frame() {
        Text& t = mine();
        while (t.own_at != t.own_mark) {
            const Id h = *--t.own_at;
            if (g_table[h.id()].version == h.version()) end_string(t, h.id());
        }
        t.own_mark = t.own_first + outer_mark;
        t.depth = outer_depth;
    }
    Frame(const Frame&) = delete;
    Frame& operator=(const Frame&) = delete;
};

__attribute__((noinline)) inline void more_owned(Text& t) {
    Id* w = t.own_mark;
    for (Id* i = w; i != t.own_at; ++i) if (g_table[i->id()].version == i->version()) *w++ = *i;
    t.own_at = w;
    const size_t n = size_t(w - t.own_first), mark = size_t(t.own_mark - t.own_first);
    if (n * 2 >= t.own_room) {
        const size_t room = std::max(size_t(1024), t.own_room * 2);
        Id* m = static_cast<Id*>(std::realloc(static_cast<void*>(t.own_first), room * sizeof(Id)));
        if (!m) stop("out of memory");
        t.own_first = m;
        t.own_mark = m + mark;
        t.own_at = m + n;
        t.own_room = room;
    }
    t.own_limit = t.own_first + t.own_room;
}

TOPSTACK_HEAP_INLINE void own(Text& t, Id h) {
    const unsigned d = heap_hook::depth;
    if (!d) return;
    if (TOPSTACK_HEAP_UNLIKELY(t.depth != d)) heap_new<Frame>();
    if (TOPSTACK_HEAP_UNLIKELY(t.own_at == t.own_limit)) more_owned(t);
    *t.own_at++ = h;
}

} // namespace detail

class Str {
    using Entry = detail::text::Entry;
    using Text = detail::text::Text;
    using Spine = detail::text::Spine;
    using Piece = detail::text::Piece;
    using size_t = std::size_t;

public:
    using value_type = char;

    constexpr Str() = default;                     // empty; becomes a string of its own when it grows
    Str(std::string_view s) : Str(make(s, true)) {}
    Str(const char* s) : Str(make(std::string_view(s), true)) {}
    static Str keep(std::string_view s) { return make(s, false); }        // no Scope owns it
    static Str keep(const char* s) { return make(std::string_view(s), false); }
    static Str keep(const Str& s) { return s.copy_as(false); }

    // Ends the string. Every Str that names it is then stale.
    void free() const {
        if (!id()) return;
        entry();
        namespace d = detail::text;
        Text& t = d::mine();
        if (t.own_at != t.own_mark && t.own_at[-1].h == h_) --t.own_at;      // the newest its Scope owns
        d::end_string(t, id());
    }
    bool alive() const { return detail::text::g_table[id()].version == version(); }

    size_t size() const { const Entry& e = entry(); return e.many() ? total(e) : e.n; }
    size_t length() const { return size(); }
    bool empty() const { return entry().n == 0; }

    // Not checked against size(), like std::string's and GrowBuf's.
    TOPSTACK_HEAP_INLINE char& operator[](size_t i) const {
        const Entry& e = entry();
        char* const p = e.p;                       // (read on both paths, so a loop can keep it)
        if (TOPSTACK_HEAP_LIKELY(!e.many())) return p[i];
        return far(e, i);
    }
    char& front() const { return (*this)[0]; }
    char& back() const {
        const Entry& e = entry();
        return e.many() ? e.tail().at[-1] : e.p[e.n - 1];
    }

    // For many s[i] in a row, above all in a string in several pieces: remembers the piece it is
    // in, and goes to the table only for another one.
    //   auto r = s.reader();
    //   for (std::size_t i = 0; i < n; ++i) use(r[i]);
    // Good as long as a view is: until the string is freed or cut shorter.
    class Reader {
    public:
        TOPSTACK_HEAP_INLINE char& operator[](size_t i) {
            if (TOPSTACK_HEAP_UNLIKELY(i - lo_ >= n_)) find(i);
            return *reinterpret_cast<char*>(zero_ + i);
        }
    private:
        friend class Str;
        explicit Reader(std::uint64_t h) : h_(h) {}
        __attribute__((noinline)) void find(size_t i) {
            Str s;
            s.h_ = h_;
            const Entry& e = s.entry();
            const Piece* q = nullptr;
            if (e.many()) { q = &e.s->piece[e.s->count - 1]; while (q->start > i) --q; }
            lo_ = q ? q->start : 0;
            n_ = q ? piece_n(e, size_t(q - e.s->piece)) : size_t(e.n);     // (not its room: that can be lent)
            zero_ = reinterpret_cast<std::uintptr_t>(q ? q->p : e.p) - lo_;
        }
        std::uintptr_t zero_ = 0;                  // where character 0 would be, by this piece
        size_t lo_ = 0, n_ = 0;                    // the characters it holds
        std::uint64_t h_;
    };
    Reader reader() const { return Reader(h_); }

    // The pieces in order, as string_views.
    unsigned pieces() const { const Entry& e = entry(); return e.many() ? e.s->count : 1; }
    std::string_view piece(unsigned i) const {
        const Entry& e = entry();
        if (!e.many()) return {e.p, e.n};
        return {e.s->piece[i].p, piece_n(e, i)};
    }
    // The whole string. It has to be in one piece.
    std::string_view view() const {
        const Entry& e = entry();
        if (TOPSTACK_HEAP_UNLIKELY(e.many())) detail::text::stop("view() of a string in several pieces (use flat(), or reserve() before it grows)");
        return {e.p, e.n};
    }
    Str flat() const { return entry().many() ? copy() : *this; }
    Str copy() const { return copy_as(true); }

    class iterator {
    public:
        using iterator_category = std::forward_iterator_tag;
        using value_type = char;
        using difference_type = std::ptrdiff_t;
        using pointer = char*;
        using reference = char&;
        iterator() = default;
        char& operator*() const { return *p_; }
        iterator& operator++() {
            if (TOPSTACK_HEAP_UNLIKELY(++p_ == end_) && next_ != last_) { p_ = next_->p; ++next_; end_ = next_ == last_ ? tail_ : p_ + next_[-1].n; }
            return *this;
        }
        iterator operator++(int) { iterator o = *this; ++*this; return o; }
        bool operator==(const iterator& o) const { return p_ == o.p_ && end_ == o.end_; }
        bool operator==(std::default_sentinel_t) const { return p_ == end_; }
    private:
        friend class Str;
        iterator(char* p, char* e, const Piece* n, const Piece* l, char* t) : p_(p), end_(e), next_(n), last_(l), tail_(t) {}
        char* p_ = nullptr;
        char* end_ = nullptr;
        const Piece* next_ = nullptr;
        const Piece* last_ = nullptr;
        char* tail_ = nullptr;
    };
    iterator begin() const {
        const Entry& e = entry();
        if (!e.many()) return {e.p, e.p + e.n, nullptr, nullptr, nullptr};
        const Spine* s = e.s;                // (at least two pieces)
        return {s->piece[0].p, s->piece[0].p + s->piece[0].n, s->piece + 1, s->piece + s->count, e.tail().at};
    }
    std::default_sentinel_t end() const { return {}; }

    // Growing: nothing already there moves
    TOPSTACK_HEAP_INLINE void push_back(char c) {
        Entry& e = to_grow();
        if (const u32_t n = e.n; TOPSTACK_HEAP_LIKELY(n < e.cap)) { e.n = n + 1; e.p[n] = c; return; }
        if (e.many()) {
            detail::text::Tail& m = e.tail();
            if (TOPSTACK_HEAP_LIKELY(m.left != 0)) { --m.left; char* q = m.at; m.at = q + 1; *q = c; return; }
        }
        *grow(e, 1).first = c;
    }
    TOPSTACK_HEAP_INLINE Str& append(std::string_view s) {
        Entry& e = to_grow();
        const size_t n = s.size();
        if (const u32_t k = e.n; TOPSTACK_HEAP_LIKELY(k + n <= e.cap)) { e.n = u32_t(k + n); put(e.p + k, s.data(), n); return *this; }
        if (e.many()) {
            detail::text::Tail& m = e.tail();
            if (n <= m.left) { char* q = m.at; m.at += n; m.left -= n; put(q, s.data(), n); return *this; }
        }
        grow_by(e, s);
        return *this;
    }
    TOPSTACK_HEAP_INLINE Str& append(const char* s) { return append(std::string_view(s)); }
    Str& append(const Str& s) {                    // (also s itself)
        size_t left = s.size();
        for (unsigned i = 0; left; ++i) {
            std::string_view v = s.piece(i).substr(0, left);
            left -= v.size();
            append(v);
        }
        return *this;
    }
    Str& append_int(long long v) {
        char b[24];
        return append(std::string_view(b, size_t(std::to_chars(b, b + sizeof b, v).ptr - b)));
    }
    // What printf prints for "%.*f" (std::to_string of a double: 6 digits), or for "%.*g" if not fixed (std::cout: 6 digits). At most 60 digits.
    Str& append_double(double v, int digits = 6, bool fixed = true) {
        char b[400];                               // the longest: a sign, 309 digits, the point and 60 more
        const int n = std::snprintf(b, sizeof b, fixed ? "%.*f" : "%.*g", digits < 0 ? 0 : digits > 60 ? 60 : digits, v);
        return append(std::string_view(b, n > 0 ? size_t(n) : 0));
    }
    TOPSTACK_HEAP_INLINE Str& operator+=(char c) { push_back(c); return *this; }
    TOPSTACK_HEAP_INLINE Str& operator+=(std::string_view s) { return append(s); }
    TOPSTACK_HEAP_INLINE Str& operator+=(const char* s) { return append(std::string_view(s)); }
    Str& operator+=(const Str& s) { return append(s); }

    // Room for n characters in all; an empty string then stays in one piece up to there.
    void reserve(size_t n) {
        Entry& e = to_grow();
        namespace d = detail::text;
        Text& t = d::mine();
        if (e.many() || n <= e.cap || n >= d::kPieceMax) return;
        if (size_t cap = e.cap; e.p != e.in && extend(t, e.p, cap, n)) { e.cap = u32_t(cap); return; }
        if (!e.n) { if (e.p && e.p != e.in) d::give(t, e.p, e.cap); set_first(t, e, n); }
        // (with something in it already it would have to move: it goes on in a new piece when it grows)
    }

    // Getting shorter
    void pop_back() { truncate(size() - 1); }
    void clear() { if (id()) truncate(0); }
    void truncate(size_t n) {
        Entry& e = entry();
        if (n > size()) detail::text::stop("truncate to more characters than the string has");
        if (!e.many()) { if (id()) e.n = u32_t(n); return; }
        namespace d = detail::text;
        Text& t = d::mine();
        Spine* s = e.s;
        s->piece[s->count - 1].n = d::last_n(e);
        while (s->count > 1 && s->piece[s->count - 1].start >= n) {
            const Piece& q = s->piece[--s->count];
            d::give(t, q.p, q.cap);
        }
        const Piece q = s->piece[s->count - 1];
        if (s->count == 1) {
            d::give(t, reinterpret_cast<char*>(s), d::spine_bytes(s->room));
            const bool in = e.n == d::kManyIn;
            e.n = u32_t(n);
            e.p = q.p;
            if (!in) e.cap = u32_t(q.cap);
            return;
        }
        e.tail() = {q.p + (n - q.start), q.cap - (n - q.start)};
    }

    // New strings
    Str substr(size_t from, size_t n = ~size_t(0)) const {
        const size_t len = size();
        if (from > len) detail::text::stop("substr from past the end");
        n = std::min(n, len - from);
        if (!entry().many()) return Str(std::string_view(entry().p + from, n));
        Str r = blank(n, true);
        copy_out(from, n, detail::text::g_table[r.id()].p);
        return r;
    }
    friend Str operator+(const Str& a, const Str& b) {
        const size_t n = a.size(), m = b.size();
        Str r = blank(n + m, true);
        char* p = detail::text::g_table[r.id()].p;
        a.copy_out(0, n, p);
        b.copy_out(0, m, p + n);
        return r;
    }
    friend Str operator+(const Str& a, std::string_view b) {
        const size_t n = a.size();
        Str r = blank(n + b.size(), true);
        char* p = detail::text::g_table[r.id()].p;
        a.copy_out(0, n, p);
        put(p + n, b.data(), b.size());
        return r;
    }
    friend Str operator+(std::string_view a, const Str& b) {
        Str r = blank(a.size() + b.size(), true);
        char* p = detail::text::g_table[r.id()].p;
        put(p, a.data(), a.size());
        b.copy_out(0, b.size(), p + a.size());
        return r;
    }
    friend Str operator+(const Str& a, const char* b) { return a + std::string_view(b); }
    friend Str operator+(const char* a, const Str& b) { return std::string_view(a) + b; }

    // ---- Comparing and searching ----
    static constexpr size_t npos = ~size_t(0);
    TOPSTACK_HEAP_INLINE friend bool operator==(const Str& a, const Str& b) {
        const Entry& x = a.entry();
        const Entry& y = b.entry();
        if (TOPSTACK_HEAP_LIKELY(!x.many() && !y.many())) return x.n == y.n && (x.n == 0 || std::memcmp(x.p, y.p, x.n) == 0);
        return a.size() == b.size() && a.compare(b) == 0;
    }
    TOPSTACK_HEAP_INLINE friend bool operator==(const Str& a, std::string_view b) {
        const Entry& x = a.entry();
        if (TOPSTACK_HEAP_LIKELY(!x.many())) return x.n == b.size() && (x.n == 0 || std::memcmp(x.p, b.data(), x.n) == 0);
        if (a.size() != b.size()) return false;
        for (unsigned i = 0; i < x.s->count; ++i) {
            const std::string_view v = a.piece(i);
            if (std::memcmp(v.data(), b.data() + x.s->piece[i].start, v.size()) != 0) return false;
        }
        return true;
    }
    friend bool operator==(const Str& a, const char* b) { return a == std::string_view(b); }
    friend std::strong_ordering operator<=>(const Str& a, const Str& b) { return a.compare(b) <=> 0; }
    friend std::strong_ordering operator<=>(const Str& a, std::string_view b) {
        const Entry& x = a.entry();
        if (!x.many()) return std::string_view(x.p, x.n).compare(b) <=> 0;
        size_t at = 0;
        for (unsigned i = 0; i < x.s->count; ++i) {
            const std::string_view v = a.piece(i), r = b.substr(std::min(at, b.size()), v.size());
            if (int c = v.compare(r)) return c <=> 0;
            at += v.size();
        }
        return at <=> b.size();
    }
    friend std::strong_ordering operator<=>(const Str& a, const char* b) { return a <=> std::string_view(b); }
    int compare(const Str& o) const {
        const Entry& x = entry();
        const Entry& y = o.entry();
        if (TOPSTACK_HEAP_LIKELY(!x.many() && !y.many())) return std::string_view(x.p, x.n).compare(std::string_view(y.p, y.n));
        const unsigned na = pieces(), nb = o.pieces();
        unsigned i = 0, j = 0;
        std::string_view a = piece(0), b = o.piece(0);
        for (;;) {
            while (a.empty() && ++i < na) a = piece(i);
            while (b.empty() && ++j < nb) b = o.piece(j);
            if (a.empty() || b.empty()) return int(b.empty()) - int(a.empty());
            const size_t n = std::min(a.size(), b.size());
            if (int c = std::memcmp(a.data(), b.data(), n)) return c;
            a.remove_prefix(n);
            b.remove_prefix(n);
        }
    }
    size_t find(char c, size_t from = 0) const {
        const unsigned k = pieces();
        size_t at = 0;
        for (unsigned i = 0; i < k; ++i) {
            const std::string_view v = piece(i);
            if (from < at + v.size()) {
                const size_t r = v.find(c, from > at ? from - at : 0);
                if (r != npos) return at + r;
            }
            at += v.size();
        }
        return npos;
    }
    size_t find(std::string_view s, size_t from = 0) const {
        const Entry& e = entry();
        if (!e.many()) return std::string_view(e.p, e.n).find(s, from);
        const size_t n = size();
        if (s.empty()) return from <= n ? from : npos;
        for (size_t i = find(s[0], from); i != npos && s.size() <= n - i; i = find(s[0], i + 1)) {
            size_t j = 1;
            while (j < s.size() && (*this)[i + j] == s[j]) ++j;
            if (j == s.size()) return i;
        }
        return npos;
    }
    // Copies n characters from position from on to p.
    void copy_out(size_t from, size_t n, char* p) const {
        const Entry& e = entry();
        if (TOPSTACK_HEAP_LIKELY(!e.many())) { put(p, e.p + from, n); return; }
        for (u32_t i = 0; n; ++i) {
            const Piece& q = e.s->piece[i];
            const size_t len = piece_n(e, i);
            if (from >= q.start + len) continue;
            const size_t o = from - q.start, m = std::min(n, len - o);
            std::memcpy(p, q.p + o, m);
            p += m; from += m; n -= m;
        }
    }
    std::uint64_t hash() const {
        const Entry& e = entry();
        if (TOPSTACK_HEAP_LIKELY(!e.many())) return Hash<std::string_view>{}(std::string_view(e.p, e.n));
        const size_t n = size();                   // the same number as for the string in one piece
        std::vector<char> b(n);
        copy_out(0, n, b.data());
        return Hash<std::string_view>{}(std::string_view(b.data(), n));
    }
    void write(std::FILE* f) const {
        for (unsigned i = 0, k = pieces(); i < k; ++i) { const std::string_view v = piece(i); std::fwrite(v.data(), 1, v.size(), f); }
    }
    template <class Tr> friend std::basic_ostream<char, Tr>& operator<<(std::basic_ostream<char, Tr>& o, const Str& s) {
        for (unsigned i = 0, k = s.pieces(); i < k; ++i) { const std::string_view v = s.piece(i); o.write(v.data(), std::streamsize(v.size())); }
        return o;
    }

private:
    using u32_t = std::uint32_t;
    std::uint64_t h_ = 0;                          // the version above the number, in one word
    constexpr Str(u32_t i, u32_t v) : h_(std::uint64_t(v) << 32 | i) {}
    constexpr u32_t id() const { return u32_t(h_); }
    constexpr u32_t version() const { return u32_t(h_ >> 32); }

    TOPSTACK_HEAP_INLINE Entry& entry() const {
        Entry& e = detail::text::g_table[id()];
#ifndef TOPSTACK_STR_UNCHECKED                      // (only to measure what the check costs)
        if (TOPSTACK_HEAP_UNLIKELY(e.version != version())) detail::text::stop("use of a string that was freed (or whose Scope has closed)");
#endif
        return e;
    }
    TOPSTACK_HEAP_INLINE Entry& to_grow() {
        if (TOPSTACK_HEAP_UNLIKELY(!id())) h_ = begin_one();
        return entry();
    }
    // Short copies without a call.
    TOPSTACK_HEAP_INLINE static void put(char* q, const char* s, size_t n) {
        if (TOPSTACK_HEAP_LIKELY(n <= 16)) {
            if (n >= 8) { char a[8], b[8]; std::memcpy(a, s, 8); std::memcpy(b, s + n - 8, 8); std::memcpy(q, a, 8); std::memcpy(q + n - 8, b, 8); }
            else if (n >= 4) { char a[4], b[4]; std::memcpy(a, s, 4); std::memcpy(b, s + n - 4, 4); std::memcpy(q, a, 4); std::memcpy(q + n - 4, b, 4); }
            else if (n) { const char a = s[0], b = s[n >> 1], c = s[n - 1]; q[0] = a; q[n >> 1] = b; q[n - 1] = c; }
        } else std::memcpy(q, s, n);
    }
    static size_t total(const Entry& e) { return e.s->piece[e.s->count - 1].start + detail::text::last_n(e); }
    static size_t piece_n(const Entry& e, size_t i) { return i + 1 == e.s->count ? detail::text::last_n(e) : e.s->piece[i].n; }
    // A run for a string of len characters that is to grow by n now: want, or less of what another
    // one leaves unused.
    static char* room_to_grow(Text& t, Entry& e, size_t want, size_t n, size_t len, size_t& cap) {
        namespace d = detail::text;
        if (TOPSTACK_HEAP_UNLIKELY(t.lenders.size() >= t.clean_at)) d::forget_ended(t);
        const unsigned c = d::class_of(want);
        char* p = nullptr;
        if (want < 128) { cap = d::class_size(c); return d::take(t, c); }      // too little to lend any of it
        if (want <= d::kGrow && !t.runs[c]) p = d::borrow(t, d::class_size(c), std::max(n, want / 2), cap);
        if (!p) { cap = d::class_size(c); p = d::take(t, c); }
        const u32_t room = u32_t(std::min(cap, size_t(1) << 20));
        t.lenders.push_back({std::uint64_t(e.version) << 32 | std::uint64_t(&e - d::g_table), u32_t(len), room});
        t.ahead += room;
        return p;
    }
    __attribute__((noinline)) static std::uint64_t begin_one() { return start(true).h_; }
    static void set_first(Text& t, Entry& e, size_t n) {
        const unsigned c = detail::text::class_of(n);
        e.p = detail::text::take(t, c);
        e.cap = u32_t(detail::text::class_size(c));
    }
    TOPSTACK_HEAP_INLINE static Str start(bool owned) {          // no characters, no room yet
        namespace d = detail::text;
        Text& t = d::mine();
        const u32_t id = d::take_id(t);
        Entry& e = d::g_table[id];
        e.n = 0;
        e.p = nullptr;                             // (made empty: the first characters take a run, that can grow)
        e.cap = 0;
        const Str r(id, e.version);
        if (owned) d::own(t, {r.h_});
        return r;
    }
    TOPSTACK_HEAP_INLINE static Str blank(size_t n, bool owned) {   // n characters, not set yet
        namespace d = detail::text;
        Text& t = d::mine();
        const u32_t id = d::take_id(t);
        Entry& e = d::g_table[id];
        const Str r(id, e.version);
        if (TOPSTACK_HEAP_LIKELY(n - 1 < sizeof e.in)) { e.p = e.in; e.cap = sizeof e.in; }
        else if (n) {
            if (n >= d::kPieceMax) d::stop("a string of more than 1.5 GB");
            set_first(t, e, n);
        } else { e.p = nullptr; e.cap = 0; }
        e.n = u32_t(n);
        if (owned) d::own(t, {r.h_});
        return r;
    }
    TOPSTACK_HEAP_INLINE static Str make(std::string_view s, bool owned) {
        Str r = blank(s.size(), owned);
        put(detail::text::g_table[r.id()].p, s.data(), s.size());
        return r;
    }
    Str copy_as(bool owned) const {
        const size_t n = size();
        Str r = blank(n, owned);
        copy_out(0, n, detail::text::g_table[r.id()].p);
        return r;
    }
    // (pure: a loop over s[i] may keep what it read of the string)
    __attribute__((noinline, pure)) static char& farther(const Entry& e, size_t i) {
        const Piece* q = &e.s->piece[e.s->count - 2];
        while (q->start > i) --q;
        return q->p[i - q->start];
    }
    TOPSTACK_HEAP_INLINE static char& far(const Entry& e, size_t i) {      // the last piece is about half of it
        const Piece& q = e.s->piece[e.s->count - 1];
        return TOPSTACK_HEAP_LIKELY(i >= q.start) ? q.p[i - q.start] : farther(e, i);
    }
    // Makes the run at p longer where it is, to hold n: only the last one taken can be.
    static bool extend(Text& t, char* p, size_t& cap, size_t n) {
        namespace d = detail::text;
        if (!cap || p + cap != t.bump) return false;
        const size_t c = d::class_size(d::class_of(n));
        if (TOPSTACK_HEAP_UNLIKELY(size_t(t.ready - p) < c)) {
            if (size_t(t.end - p) < c) return false;
            d::more_room(t, c - cap);
        }
        t.bump = p + c;
        cap = c;
        return true;
    }
    struct Room { char* first; size_t n; };
    // The string is n longer afterwards, by at least one character and at most n: where they are.
    __attribute__((noinline)) static Room grow(Entry& e, size_t n) {
        namespace d = detail::text;
        Text& t = d::mine();
        if (!e.many()) {
            size_t cap = e.cap;
            if (!cap) { e.p = room_to_grow(t, e, std::min(d::kPieceMax, std::max(n, t.usual)), n, 0, cap); e.cap = u32_t(cap); }
            else if (e.n + n > cap && e.p != e.in && extend(t, e.p, cap, std::min(d::kPieceMax, std::max(e.n + n, cap + cap / 4)))) e.cap = u32_t(cap);
            if (e.n < cap) {
                const size_t m = std::min(n, cap - e.n);
                char* q = e.p + e.n;
                e.n += u32_t(m);
                return {q, m};
            }
            constexpr u32_t room = 3;
            auto* s = ::new (static_cast<void*>(d::take(t, d::class_of(d::spine_bytes(room))))) Spine;
            s->count = 1; s->room = room;
            s->piece[0] = {e.p, e.n, cap, 0};
            const d::Tail full{e.p + e.n, 0};
            const bool in = e.p == e.in;
            e.s = s;
            e.n = in ? d::kManyIn : d::kMany;
            e.tail() = full;
        }
        Spine* s = e.s;
        Piece* q = &s->piece[s->count - 1];
        d::Tail* m = &e.tail();
        if (s->count > 1 && n > m->left) {
            const size_t have = q->cap - m->left;
            const size_t want = std::min(std::max(have + n, q->cap + q->cap / 4), d::kPieceMax - std::min(d::kPieceMax, q->start));
            if (want > q->cap && extend(t, q->p, q->cap, want)) m->left = q->cap - have;
        }
        if (!m->left) {
            q->n = q->cap;
            const size_t len = q->start + q->n;
            if (len >= d::kPieceMax) d::stop("a string of more than 1.5 GB");
            if (s->count == s->room) {
                const size_t old = d::spine_bytes(s->room);
                const u32_t room = s->room * 2 + 1;
                char* to = d::take(t, d::class_of(d::spine_bytes(room)));
                std::memcpy(to, static_cast<void*>(s), sizeof(Spine) + (s->room - 1) * sizeof(Piece));
                d::give(t, reinterpret_cast<char*>(s), old);
                e.s = s = reinterpret_cast<Spine*>(to);
                s->room = room;
                m = &e.tail();
            }
            if (s->count == 1 && e.n == d::kMany && len <= d::class_size(d::class_of(t.usual))) t.usual = std::min(d::kGrow, t.usual + t.usual / 8);
            size_t cap;
            const size_t want = std::min(std::max({n, len, t.usual, std::min(d::kGrow, 4 * q->cap)}), d::kPieceMax - len);
            char* p = room_to_grow(t, e, want, std::min(n, want), len, cap);
            q = &s->piece[s->count++];
            *q = {p, 0, cap, len};
            *m = {p, cap};
        }
        const size_t k = std::min(n, m->left);
        char* at = m->at;
        m->at += k;
        m->left -= k;
        return {at, k};
    }
    __attribute__((noinline)) static void grow_by(Entry& e, std::string_view s) {
        while (!s.empty()) {
            const Room r = grow(e, s.size());
            std::memcpy(r.first, s.data(), r.n);
            s.remove_prefix(r.n);
        }
    }
};
static_assert(sizeof(Str) == 8 && std::is_trivially_copyable_v<Str>);

template <> struct Hash<Str> { std::uint64_t operator()(const Str& s) const { return s.hash(); } };

} // namespace topstack

template <> struct std::hash<topstack::Str> {
    // the same as a std::string with these characters has, so a std::unordered_map goes over its elements in the same order with either
    std::size_t operator()(const topstack::Str& s) const noexcept {
        if (s.pieces() == 1) return std::hash<std::string_view>{}(s.view());
        topstack::Str t = s.copy(); const std::size_t h = std::hash<std::string_view>{}(t.view()); t.free(); return h;
    }
};
