// CompactStack: random walks against a std::vector, Stack's typed API, pinned elements,
// codec round trips at the edges, and deep reads that make the cache grow and step aside.
#include <topstack/compact_stack.hpp>

#include <cstdint>
#include <cstdio>
#include <limits>
#include <vector>

using namespace topstack;
using cstack::Columns;
using cstack::DeltaPack;
using cstack::Raw;

static int failures = 0;
#define CHECK(cond)                                                     \
    do {                                                                \
        if (cond) std::printf("PASS  %s\n", #cond);                     \
        else { std::printf("FAIL  %s  (line %d)\n", #cond, __LINE__);   \
               ++failures; }                                            \
    } while (0)

static std::uint64_t rng = 88172645463325252ull;
static std::uint64_t next() {
    rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17;
    return rng;
}

struct Reading {
    std::int64_t ts;
    std::uint32_t sensor;
    float value;
    std::uint16_t status;
    bool operator==(const Reading&) const = default;
};
struct Opaque {   // not an aggregate of plain fields: stored with Raw
    Opaque() = default;
    explicit Opaque(std::uint64_t v) : a(v), b(~v) {}
    bool operator==(const Opaque&) const = default;
private:
    std::uint64_t a = 0, b = 0;
};

static_assert(std::is_same_v<cstack::default_codec<std::uint64_t>, DeltaPack<std::uint64_t>>);
static_assert(std::is_same_v<cstack::default_codec<Reading>, Columns<Reading>>);
static_assert(std::is_same_v<cstack::default_codec<Opaque>, Raw<Opaque>>);

template <class T, class Codec, class Make>
static void stack_case(const char* name, Make make, std::size_t plain_blocks = 1) {
    typename CompactStack<T, Codec>::Options o;
    o.start_bytes = 4096;
    CompactStack<T, Codec> s(o, plain_blocks);
    std::vector<T> ref;
    std::size_t k = 0;
    bool ok = true;
    // random walk with drift: grows to tens of blocks, pops through many of them
    for (int step = 0; step < 400'000; ++step) {
        int phase = (step / 50'000) % 2;     // grow, then shrink
        bool up = ref.empty() || (next() % 100) < (phase == 0 ? 70u : 30u);
        if (up) {
            T v = make(k++);
            s.push(v);
            ref.push_back(v);
        } else {
            if (!(s.top() == ref.back())) ok = false;
            if (!(s.pop() == ref.back())) ok = false;
            ref.pop_back();
        }
        if (step % 97 == 0 && !ref.empty()) {
            std::size_t d = next() % ref.size();
            if (!(s.peek(d) == ref[ref.size() - 1 - d])) ok = false;
        }
        if (s.size() != ref.size()) ok = false;
    }
    // Stack's API, typed: marks, make, make_array, free_top
    {
        auto m = s.mark();
        std::size_t was = ref.size();
        T* p = s.make(make(k));
        CHECK(p != nullptr && *p == make(k));
        std::vector<T> arr;
        for (std::size_t j = 0; j < 3 * CompactStack<T, Codec>::block + 5; ++j) arr.push_back(make(k + 1 + j));
        std::size_t first = s.make_array(arr.size(), arr.data());
        CHECK(first == was + 1);
        bool same = true;
        for (std::size_t j = 0; j < arr.size(); j += 37) same = same && s.get(first + j) == arr[j];
        CHECK(same);
        CHECK(!s.free_top(first, 1));             // not the top
        CHECK(s.free_top(first, arr.size()));     // the whole array is the top
        CHECK(s.size() == was + 1);
        std::size_t z = s.make_array(10);
        CHECK(z == was + 1 && s.get(z + 9) == T{});
        CHECK(s.used() == s.size() * sizeof(T));
        s.rewind(m);
        CHECK(s.size() == was);
        CHECK(was == 0 || s.top() == ref.back());
    }
    // pinned: pointers that last until the element is popped, through encodes and refills
    while (ref.size() < 5000) {
        T v = make(k++);
        s.push(v);
        ref.push_back(v);
    }
    {
        constexpr std::size_t B = CompactStack<T, Codec>::block;
        auto m = s.mark();
        std::size_t was = ref.size();
        std::size_t d1 = 3, d2 = ref.size() / 2;
        T* p1 = s.pin(d1);
        T* p2 = s.pin(d2);
        CHECK(p1 && p2 && *p1 == ref[d1] && *p2 == ref[d2]);
        CHECK(s.pin(d1) == p1);                    // pinning again gives the same pointer
        T* top = s.make(pinned, make(k + 7000));
        CHECK(top && *top == make(k + 7000));
        CHECK(s.pin_count() == 3);
        for (std::size_t j = 0; j < 5 * B; ++j) s.push(make(k + 8000 + j));   // encode below
        *p1 = make(k + 1);
        *p2 = make(k + 2);
        *top = make(k + 3);
        CHECK(s.get(d1) == make(k + 1) && s.get(d2) == make(k + 2) && s.get(was) == make(k + 3));
        CHECK(s.peek(s.size() - 1 - d2) == make(k + 2));
        std::size_t n = 0;
        bool fe = true;
        s.for_each([&](const T& v) {
            if (n == d1) fe = fe && v == make(k + 1);
            else if (n == d2) fe = fe && v == make(k + 2);
            else if (n == was) fe = fe && v == make(k + 3);
            else if (n < was) fe = fe && v == ref[n];
            ++n;
        });
        CHECK(fe && n == s.size());
        s.pop(5 * B);                              // back down to the pinned top, refilling
        CHECK(s.top() == make(k + 3));
        CHECK(*p1 == make(k + 1) && *p2 == make(k + 2));
        CHECK(s.pop() == make(k + 3));             // popping it drops the pin
        CHECK(s.pin_count() == 2 && s.size() == was);
        s.truncate(d2);                            // drops the pin at d2, keeps d1's
        CHECK(s.pin_count() == 1 && *p1 == make(k + 1) && s.get(d1) == make(k + 1));
        CHECK(!s.pinned_at(d2) && s.pinned_at(d1));
        for (std::size_t j = d2; j < was; ++j) s.push(ref[j]);    // restore what truncate took
        ref[d1] = make(k + 1);
        CHECK(s.size() == was && s.top() == ref.back());
        (void)m;
    }
    std::printf("%s: size %zu, refills %llu, hit rate %.5f\n", name, ref.size(),
                (unsigned long long)s.refills(), s.stats().hit_rate());
    CHECK(ok);
    // drain completely
    ok = true;
    while (!ref.empty()) {
        if (!(s.pop() == ref.back())) ok = false;
        ref.pop_back();
    }
    CHECK(ok);
    CHECK(s.empty());
    // pop(n) and oscillation at a block boundary
    for (std::size_t i = 0; i < 3 * CompactStack<T, Codec>::block + 1; ++i) { s.push(make(i)); ref.push_back(make(i)); }
    s.reset_stats();
    for (int r = 0; r < 10'000; ++r) {
        if (r % 2) { s.push(make(r)); ref.push_back(make(r)); }
        else { s.pop(); ref.pop_back(); }
    }
    CHECK(s.refills() <= 1);
    s.pop(5000);
    ref.resize(ref.size() - 5000);
    ok = s.size() == ref.size();
    for (std::size_t i = 0; i < ref.size(); ++i) if (!(s.get(i) == ref[i])) ok = false;
    CHECK(ok);
}


// Every value pushed comes back exactly, including the edges of the type, in each of
// DeltaPack's two forms (deltas, offsets from the smallest) and across block boundaries.
template <class I>
static void edges_case(const char* name) {
    using L = std::numeric_limits<I>;
    std::vector<I> vals;
    for (std::size_t k = 0; k < 3 * 4096 + 77; ++k) {
        switch ((k / 300) % 5) {
        case 0: vals.push_back(static_cast<I>(k)); break;                          // sorted
        case 1: vals.push_back(static_cast<I>(next())); break;                     // random, full width
        case 2: vals.push_back(k % 2 ? L::max() : L::min()); break;                // extremes
        case 3: vals.push_back(static_cast<I>(L::max() - static_cast<I>(k % 7))); break;   // near max
        default: vals.push_back(static_cast<I>(100 - static_cast<I>(k % 200))); break;     // small, mixed sign
        }
    }
    CompactStack<I> s;
    for (I v : vals) s.push(v);
    bool ok = s.size() == vals.size();
    for (std::size_t i = 0; i < vals.size(); ++i) ok = ok && s.get(i) == vals[i];
    std::size_t n = 0;
    s.for_each([&](I v) { ok = ok && v == vals[n++]; });
    for (std::size_t i = vals.size(); i-- > 0;) ok = ok && s.pop() == vals[i];
    std::printf("%s: %zu values\n", name, vals.size());
    CHECK(ok && s.empty());
}

// Many deep reads at random depths: the cache grows, then reads past it; every value is
// still right, and stats add up.
static void deep_reads_case() {
    CompactStack<std::uint64_t> s;
    std::vector<std::uint64_t> ref;
    for (std::size_t k = 0; k < 2'000'000; ++k) {
        std::uint64_t v = 5'000'000 + k * 7 + k % 3;
        s.push(v);
        ref.push_back(v);
    }
    bool ok = true;
    for (int r = 0; r < 3'000'000; ++r) {
        std::size_t i = (r % 4 == 0) ? next() % ref.size()                    // scattered
                                     : (ref.size() / 3 + next() % 20'000);    // a hot region
        ok = ok && s.at(i) == ref[i];
    }
    auto st = s.stats();
    std::printf("deep reads: hit rate %.4f, cache %zu bytes, memory %zu of %zu plain\n", st.hit_rate(), st.bytes,
                s.memory_bytes(), ref.size() * sizeof(std::uint64_t));
    CHECK(ok);
    CHECK(st.reads == 3'000'000 && st.misses <= st.reads);
    CHECK(s.memory_bytes() < ref.size() * sizeof(std::uint64_t) / 4);   // sorted ids shrink
    s.clear();
    CHECK(s.empty() && s.pin_count() == 0);
    s.push(42);
    CHECK(s.top() == 42 && s.size() == 1);
}

// Scope rewinds on destruction, across compressed blocks, and nests.
static void scope_case() {
    CompactStack<std::uint64_t> s;
    for (std::uint64_t i = 0; i < 10000; ++i) s.push(i * 3);
    {
        Scope a(s);
        for (std::uint64_t i = 0; i < 50000; ++i) s.push(i);
        {
            Scope b(s);
            for (std::uint64_t i = 0; i < 30000; ++i) s.push(7);
            CHECK(s.size() == 90000);
        }
        CHECK(s.size() == 60000);
        CHECK(s.top() == 49999);
    }
    CHECK(s.size() == 10000);
    CHECK(s.top() == 9999 * 3);
    for (std::uint64_t i = 10000; i-- > 0;) CHECK(s.pop() == i * 3);
}

int main() {
    scope_case();
    auto ids = [](std::size_t k) { return std::uint64_t(1'000'000 + k * 13 + (k * 2654435761u) % 11); };
    auto rnd = [](std::size_t k) { return std::uint64_t(k * 0x9E3779B97F4A7C15ull); };
    auto rd = [](std::size_t k) { return Reading{std::int64_t(k * 1000), std::uint32_t(k % 64), float(k % 1000) / 10, std::uint16_t(k % 100 == 0)}; };
    auto op = [](std::size_t k) { return Opaque(k * 31); };
    stack_case<std::uint64_t, DeltaPack<std::uint64_t>>("stack ids", ids);
    stack_case<std::uint64_t, DeltaPack<std::uint64_t>>("stack ids, 2 plain blocks below", ids, 2);
    stack_case<std::uint64_t, DeltaPack<std::uint64_t>>("stack ids, 3 plain blocks below", ids, 3);
    stack_case<Reading, Columns<Reading>>("stack structs", rd);
    stack_case<std::uint64_t, Raw<std::uint64_t>>("stack raw", rnd);
    stack_case<Opaque, Raw<Opaque>>("stack opaque", op);
    edges_case<std::int8_t>("edges int8");
    edges_case<std::uint16_t>("edges uint16");
    edges_case<std::int32_t>("edges int32");
    edges_case<std::uint64_t>("edges uint64");
    edges_case<std::int64_t>("edges int64");
    deep_reads_case();
    std::printf("%s\n", failures ? "SOME TESTS FAILED" : "all compact_stack tests passed");
    return failures != 0;
}
