// CompactStack<> (no element type) against a plain model: random allocations of mixed
// sizes, alignments and contents, pops, rewinds, free_top, peeks and reads, checking every
// byte that is read back and the records' sizes.
#include <topstack/compact_stack.hpp>
#include <topstack/stack_set.hpp>
#include <type_traits>
#ifndef TOPSTACK_NO_FAIL
#include <topstack/fail.hpp>
#endif

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

using namespace topstack;

static std::uint64_t rng = 0x9e3779b97f4a7c15ull;
static std::uint64_t next() {
    rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17;
    return rng;
}
static int failures = 0;
#define CHECK(c) do { if (!(c)) { std::fprintf(stderr, "check failed line %d: %s\n", __LINE__, #c); if (++failures > 20) std::exit(1); } } while (0)

struct ModelRec { std::uint64_t start, size; };
struct Frame { std::uint64_t ts; std::uint32_t id; float v; std::uint16_t st; };

// Fills p with bytes of one of several kinds, from counter c.
static void fill(unsigned char* p, std::size_t n, std::uint64_t& c, int kind) {
    if (kind == 0) {                       // random bytes
        for (std::size_t k = 0; k < n; ++k) p[k] = static_cast<unsigned char>(next());
    } else if (kind == 1) {                // rising u64 words
        for (std::size_t k = 0; k < n; k += 8) { std::uint64_t v = c += 1 + next() % 9; std::memcpy(p + k, &v, std::min<std::size_t>(8, n - k)); }
    } else if (kind == 2) {                // rising u32 words
        for (std::size_t k = 0; k < n; k += 4) { std::uint32_t v = static_cast<std::uint32_t>(c += 1 + next() % 5); std::memcpy(p + k, &v, std::min<std::size_t>(4, n - k)); }
    } else {                               // a repeated small pattern
        for (std::size_t k = 0; k < n; ++k) p[k] = static_cast<unsigned char>((c + k) % 7);
    }
}

static void run(std::uint64_t seed, std::size_t steps, bool big) {
    rng = seed;
    CompactStack<> s;
    std::vector<unsigned char> img;     // bytes [0, top)
    std::vector<ModelRec> recs;
    std::uint64_t top = 0, c = 1000;
    std::vector<CompactStack<>::Mark> marks;
    auto drop_stale = [&] { while (!marks.empty() && (marks.back().records_ > recs.size() || marks.back().top_ > top)) marks.pop_back(); };
    std::size_t peeks = 0;
    for (std::size_t step = 0; step < steps; ++step) {
        unsigned r = next() % 100;
        bool grow_phase = (step / 20000) % 2 == 0;
        if (r < (grow_phase ? 62u : 42u)) {                            // allocate
            std::size_t align = std::size_t(1) << (next() % 7);       // 1 to 64
            std::size_t size;
            unsigned shape = next() % 10;
            int kind = static_cast<int>(next() % 4);
            void* p;
            std::size_t want_align = align;
            if (shape < 4) {                                          // a u64
                size = 8; want_align = 8;
                std::uint64_t v = c += 1 + next() % 20;
                p = s.make<std::uint64_t>(v);
            } else if (shape < 6) {                                   // a struct
                size = sizeof(Frame); want_align = alignof(Frame);
                Frame f{};
                f.ts = c += 15000 + next() % 100; f.id = static_cast<std::uint32_t>(next() % 50); f.v = float(next() % 1000) / 8; f.st = 0;
                p = s.make<Frame>(f);
            } else if (shape < 8) {                                   // an array of u32 or u64
                std::size_t n = next() % (big && next() % 20 == 0 ? 20000 : 300);
                if (next() & 1) {
                    std::vector<std::uint32_t> a(n);
                    if (n) fill(reinterpret_cast<unsigned char*>(a.data()), n * 4, c, kind);
                    p = s.make_array<std::uint32_t>(n, a.data());
                    size = n * 4; want_align = 4;
                } else {
                    std::vector<std::uint64_t> a(n);
                    if (n) fill(reinterpret_cast<unsigned char*>(a.data()), n * 8, c, kind);
                    p = s.make_array<std::uint64_t>(n, a.data());
                    size = n * 8; want_align = 8;
                }
            } else {                                                  // raw bytes
                size = next() % (big && next() % 30 == 0 ? 70000 : 200);
                p = s.alloc(size, align);
                if (p && size) fill(static_cast<unsigned char*>(p), size, c, kind);
            }
            CHECK(p != nullptr);
            if (!p) return;
            CHECK(reinterpret_cast<std::uintptr_t>(p) % want_align == 0);
            std::uint64_t off = s.offset_of(p);
            CHECK(off >= top && off - top < want_align);
            CHECK(off % want_align == 0);
            img.resize(off + size, 0);
            std::fill(img.begin() + top, img.begin() + off, 0);
            std::memcpy(img.data() + off, p, size);
            recs.push_back({off, size});
            top = off + size;
            CHECK(s.used() == top);
        } else if (r < 80) {                                          // pop the top record
            if (recs.empty()) continue;
            if ((next() & 1) || recs.back().size == 0) {
                s.pop_record();
            } else {
                // free_top on the top record, through a pointer to it if it's plain
                void* q = s.at_offset(recs.back().start);
                if (q) CHECK(s.free_top(q, top - recs.back().start));
                else s.pop_record();
            }
            top = recs.back().start;
            recs.pop_back();
            img.resize(top);
            CHECK(s.used() == top);
            drop_stale();
        } else if (r < 85) {                                          // take a mark
            marks.push_back(s.mark());
            CHECK(marks.back().top_ == top && marks.back().records_ == recs.size());
            if (marks.size() > 50) marks.erase(marks.begin());
        } else if (r < 88) {                                          // rewind to a mark
            drop_stale();
            if (marks.empty()) continue;
            CompactStack<>::Mark m = marks.back();
            marks.pop_back();
            s.rewind(m);
            recs.resize(m.records_);
            top = m.top_;
            img.resize(top);
            CHECK(s.used() == top);
        } else if (r < 90) {                                          // free_top into the top record
            if (recs.empty() || recs.back().size < 2) continue;
            void* q = s.at_offset(recs.back().start);
            if (!q) continue;
            std::uint64_t keep = 1 + next() % (recs.back().size - 1);
            CHECK(s.free_top(static_cast<unsigned char*>(q) + keep, top - recs.back().start - keep));
            recs.back().size = keep;
            top = recs.back().start + keep;
            img.resize(top);
            CHECK(s.used() == top);
            drop_stale();
        } else if (r < 96) {                                          // peek a record
            if (recs.empty()) continue;
            std::size_t depth = (next() & 1) ? next() % std::min<std::size_t>(recs.size(), 64) : next() % recs.size();
            const ModelRec& m = recs[recs.size() - 1 - depth];
            CHECK(s.record_size(recs.size() - 1 - depth) == m.size);
            if (m.size >= 8) {
                std::uint64_t a = s.peek<std::uint64_t>(depth), b;
                std::memcpy(&b, img.data() + m.start, 8);
                CHECK(a == b);
            }
            ++peeks;
        } else {                                                      // read a byte range
            if (top == 0) continue;
            std::uint64_t off = next() % top;
            std::size_t n = std::min<std::uint64_t>(top - off, 1 + next() % 400);
            std::vector<unsigned char> got(n);
            s.read(off, got.data(), n);
            CHECK(std::memcmp(got.data(), img.data() + off, n) == 0);
        }
        CHECK(s.records() == recs.size());
    }
    // drain, checking every record
    while (!recs.empty()) {
        const ModelRec m = recs.back();
        if (m.size >= 8) {
            std::uint64_t a = s.top<std::uint64_t>(), b;
            std::memcpy(&b, img.data() + m.start, 8);
            CHECK(a == b);
        }
        s.pop_record();
        recs.pop_back();
        CHECK(s.used() == m.start);
    }
    CHECK(s.empty());
    std::printf("seed %llu: %zu steps, %zu peeks, ok\n", (unsigned long long)seed, steps, peeks);
}

static void basics() {
    CompactStack<> s;
    // typed use: ids
    for (std::uint64_t i = 0; i < 200000; ++i) CHECK(s.push<std::uint64_t>(1'000'000 + 3 * i));
    CHECK(s.records() == 200000);
    CHECK(s.units() > 0);
    CHECK(s.memory_bytes() < 200000 * 8);   // the plain part and its tags are a fixed ~0.7 MB
    for (std::uint64_t d = 0; d < 200000; d += 997) CHECK(s.peek<std::uint64_t>(d) == 1'000'000 + 3 * (199999 - d));
    auto m = s.mark();
    for (int k = 0; k < 50000; ++k) (void)s.make<Frame>(Frame{std::uint64_t(k), 7, 1.5f, 0});
    s.rewind(m);
    CHECK(s.records() == 200000);
    for (std::uint64_t i = 200000; i-- > 0;) CHECK(s.pop<std::uint64_t>() == 1'000'000 + 3 * i);
    CHECK(s.empty() && s.used() == 0);
    // bad alignment
    CHECK(s.try_alloc(8, 3).error == AllocError::InvalidAlignment);
    CHECK(s.try_alloc(8, 8192).error == AllocError::InvalidAlignment);
    // free_top refuses what isn't the top
    void* a = s.alloc(16, 8);
    void* b = s.alloc(16, 8);
    CHECK(!s.free_top(a, 16));
    CHECK(s.free_top(b, 16));
    CHECK(s.free_top(a, 16));
    CHECK(s.empty());
}

// Long runs of one kind of record, so whole units are uniform (the fast paths):
// u64, u32, 16-byte pairs, arrays of 4 u64, and a 12-byte struct with a gap after it.
struct P16 { std::uint64_t a, b; };
struct S12 { std::uint32_t a, b, c; };
template <class T, class F> static void uniform_case(F make, std::size_t n, std::uint64_t seed) {
    CompactStack<> s;
    std::vector<T> ref;
    std::uint64_t x = seed;
    for (std::size_t i = 0; i < n; ++i) {
        x = x * 6364136223846793005ull + 1442695040888963407ull;
        T v = make(i, x);
        CHECK(s.push<T>(v));
        ref.push_back(v);
    }
    CHECK(s.units() > 0);
    for (std::size_t t = 0; t < 20000; ++t) {
        x = x * 6364136223846793005ull + 1442695040888963407ull;
        std::size_t d = (x >> 33) % n;
        T got = s.peek<T>(d);
        CHECK(std::memcmp(&got, &ref[n - 1 - d], sizeof(T)) == 0);
    }
    for (std::size_t i = n; i-- > 0;) {
        T got = s.pop<T>();
        CHECK(std::memcmp(&got, &ref[i], sizeof(T)) == 0);
    }
    CHECK(s.empty());
}
static void uniform_runs() {
    uniform_case<std::uint64_t>([](std::size_t i, std::uint64_t) { return std::uint64_t(1000 + 7 * i); }, 150000, 1);
    uniform_case<std::uint64_t>([](std::size_t, std::uint64_t x) { return x; }, 100000, 2);
    uniform_case<std::uint32_t>([](std::size_t i, std::uint64_t x) { return std::uint32_t(i * 5 + (x >> 60)); }, 150000, 3);
    uniform_case<P16>([](std::size_t i, std::uint64_t x) { return P16{i, x >> 40}; }, 80000, 4);
    uniform_case<S12>([](std::size_t i, std::uint64_t x) { return S12{std::uint32_t(i), std::uint32_t(x >> 50), 7}; }, 80000, 5);
    {   // arrays of 4 u64
        CompactStack<> s;
        const std::size_t n = 40000;
        for (std::size_t i = 0; i < n; ++i) {
            std::uint64_t v[4] = {i, i * 2, i * 3, 99};
            CHECK(s.make_array<std::uint64_t>(4, v) != nullptr);
        }
        for (std::size_t i = n; i-- > 0;) {
            CHECK(s.record_size(s.records() - 1) == 32);
            std::uint64_t v[4];
            s.read(s.used() - 32, v, 32);
            CHECK(v[0] == i && v[1] == 2 * i && v[2] == 3 * i && v[3] == 99);
            s.pop_record();
        }
    }
    {   // compression at scale: 2M sorted ids in well under a byte and a half each
        CompactStack<> s;
        for (std::uint64_t i = 0; i < 2'000'000; ++i) CHECK(s.push<std::uint64_t>(5'000'000 + 3 * i + (i % 7)));
        CHECK(s.memory_bytes() < 2'000'000 * 3 / 2);
        CHECK(s.peek<std::uint64_t>(1'500'000) == 5'000'000 + 3 * 499'999 + (499'999 % 7));
    }
    std::printf("uniform runs ok\n");
}

// Scope rewinds on destruction, across compressed units, and nests.
static void scope_case() {
    CompactStack<> s;
    for (std::uint64_t i = 0; i < 10000; ++i) CHECK(s.push<std::uint64_t>(i * 3));
    const std::size_t used = s.used(), recs = s.records();
    {
        Scope a(s);
        for (std::uint64_t i = 0; i < 50000; ++i) {
            CHECK(s.make<Frame>(Frame{i, std::uint32_t(i), 1.5f, 2}) != nullptr);
            CHECK(s.make_array<std::uint32_t>(i % 5) != nullptr || i % 5 == 0);
        }
        {
            Scope b(s);
            for (std::uint64_t i = 0; i < 30000; ++i) CHECK(s.push<std::uint16_t>(7));
        }
        CHECK(s.peek<std::uint32_t>(0) == 0 || s.record_size(s.records() - 1) == 4 * (49999 % 5));
    }
    CHECK(s.used() == used && s.records() == recs);
    for (std::uint64_t i = 10000; i-- > 0;) CHECK(s.pop<std::uint64_t>() == i * 3);
    CHECK(s.empty());
}

#ifndef TOPSTACK_NO_FAIL
// fail() jumping over CompactStack Scopes rewinds them and frees stacks made in between,
// as it does for Stack's Scope.
struct ScopeErr { int at; };
[[gnu::noinline]] static int scope_level(CompactStack<>& outer, CompactStack<std::uint64_t>& touter, int d, int fail_at) {
    Scope a(outer);
    Scope b(touter);
    BasicScope c(outer);         // the fast kind, unwound the same way
    auto e = touter.scope();
    for (int i = 0; i < 20000; ++i) {
        CHECK(outer.push<std::uint64_t>(std::uint64_t(i)));
        CHECK(touter.push(std::uint64_t(i)));
    }
    CompactStack<> local;
    for (int i = 0; i < 20000; ++i) {
        CHECK(local.push<std::uint32_t>(std::uint32_t(i)) && local.push<std::uint64_t>(std::uint64_t(i)));
        CHECK(local.make_array<std::uint16_t>(std::size_t(i % 4)) != nullptr || i % 4 == 0);
    }
    if (d == fail_at) fail(ScopeErr{d});
    if (d == 0) return 0;
    return scope_level(outer, touter, d - 1, fail_at) + 1;
}
static void scope_fail_case() {
    CompactStack<> outer;
    CompactStack<std::uint64_t> touter;
    for (int i = 0; i < 1000; ++i) {
        CHECK(outer.push<std::uint64_t>(std::uint64_t(i)));
        CHECK(touter.push(std::uint64_t(i)));
    }
    { Scope a(outer); Scope b(touter); }   // each takes its Scope stack once, and keeps it
    const int lent = default_set().lent();
    auto r = catch_from<ScopeErr>([&] { return scope_level(outer, touter, 6, 2); });
    CHECK(r.failed && r.error.at == 2);
    CHECK(outer.records() == 1000 && touter.size() == 1000 && default_set().lent() == lent);
    CHECK(detail::unwind_top == nullptr);
    auto ok = catch_from<ScopeErr>([&] { return scope_level(outer, touter, 6, -1); });
    CHECK(!ok.failed && ok.value == 6);
    CHECK(outer.records() == 1000 && touter.size() == 1000 && default_set().lent() == lent);
    for (int i = 1000; i-- > 0;) {
        CHECK(outer.pop<std::uint64_t>() == std::uint64_t(i) && touter.pop() == std::uint64_t(i));
    }
}
#endif

// One Scope type for Stack and both CompactStacks, side by side.
static void scope_mixed_case() {
    Stack& plain = plain_stack();
    CompactStack<> s;
    CompactStack<std::uint64_t> t;
    const std::size_t plain_used = plain.used();
    {
        Scope a;                 // the plain stack
        Scope b(s);
        Scope c(t);
        for (std::uint64_t i = 0; i < 40000; ++i) {
            CHECK(topstack::make<std::uint64_t>(i) != nullptr);
            CHECK(s.push<std::uint64_t>(i) && t.push(i));
        }
        CHECK(s.records() == 40000 && t.size() == 40000);
        {
            BasicScope d(s);         // the fast kind, nested in the plain kind and back
            auto e = t.scope();
            Scope f(s);
            for (std::uint64_t i = 0; i < 30000; ++i) {
                CHECK(s.push<std::uint32_t>(std::uint32_t(i)) && t.push(i));
                CHECK(topstack::make<std::uint64_t>(i) != nullptr);
            }
        }
        CHECK(s.records() == 40000 && t.size() == 40000);
    }
    CHECK(plain.used() == plain_used && s.empty() && t.empty());
    static_assert(!std::is_constructible_v<Scope, int&>, "Scope takes only stacks");
    static_assert(std::is_same_v<decltype(BasicScope(s)), BasicScope<CompactStack<>>>);
    static_assert(std::is_same_v<decltype(t.scope()), BasicScope<CompactStack<std::uint64_t>>>);
    static_assert(std::is_same_v<Scope, BasicScope<Stack>> && sizeof(Scope) == sizeof(BasicScope<Stack>));
}

int main() {
    scope_case();
    scope_mixed_case();
#ifndef TOPSTACK_NO_FAIL
    scope_fail_case();
#endif
    basics();
    uniform_runs();
    run(1, 300000, false);
    run(2, 300000, true);
    run(3, 200000, true);
    run(4, 400000, false);
    if (failures) { std::printf("%d failures\n", failures); return 1; }
    std::printf("all checks passed\n");
}
