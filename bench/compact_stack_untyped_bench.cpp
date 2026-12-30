// CompactStack<T> and CompactStack<> (no type) against topstack::Stack: time per operation,
// hit rate and memory, on stack patterns with different locality. One measurement per run:
//   compact_stack_untyped_bench <ids|times|structs|mixed> <pattern> <stack|cstack|untyped|raw|growbuf> [records]
// mixed: records cycle through a 24-byte struct, an array of 1 to 7 ids and a u32.
// patterns: drain, jitter, backtrack, walk, peek, deeppeek (see stack_ops below)
// prints a CSV line: kind,data,pattern,variant,elements,mem_bytes,ns,hit_rate,cache_bytes
// Build: g++ -std=c++20 -O2 -DNDEBUG -march=native -I include bench/compact_stack_bench.cpp
#include <topstack/compact_stack.hpp>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

using namespace topstack;
using Clock = std::chrono::steady_clock;

static std::uint64_t rng = 88172645463325252ull;
static std::uint64_t next() {
    rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17;
    return rng;
}
static double uni() { return double(next() >> 11) * (1.0 / 9007199254740992.0); }
static volatile std::uint64_t sink;

struct Reading {             // 24 bytes with padding
    std::int64_t ts;
    std::uint32_t sensor;
    float value;
    std::uint16_t status;
};

static std::vector<std::uint64_t> sorted_ids(std::size_t n) {
    std::vector<std::uint64_t> v(n);
    std::uint64_t x = 1'000'000'000;
    for (auto& e : v) e = x += 1 + next() % 20;
    return v;
}
static std::vector<std::int64_t> timestamps(std::size_t n) {
    std::vector<std::int64_t> v(n);
    std::int64_t t = 1'765'000'000'000'000'000;
    for (auto& e : v) e = t += 1'000'000 + static_cast<std::int64_t>(next() % 200'001) - 100'000;
    return v;
}
static std::vector<Reading> readings(std::size_t n) {
    std::vector<Reading> v(n);
    std::memset(v.data(), 0, n * sizeof(Reading));
    float val[64];
    for (int s = 0; s < 64; ++s) val[s] = 20.0f + static_cast<float>(s);
    std::int64_t t = 1'765'000'000'000'000'000;
    for (auto& r : v) {
        std::uint32_t s = static_cast<std::uint32_t>(next() % 64);
        val[s] += static_cast<float>(static_cast<int>(next() % 21) - 10) * 0.01f;
        r.ts = t += 15'625 + static_cast<std::int64_t>(next() % 2001) - 1000;
        r.sensor = 1000 + s;
        r.value = val[s];
        r.status = next() % 100 == 0 ? static_cast<std::uint16_t>(1 + next() % 8) : 0;
    }
    return v;
}
static std::uint64_t fold(std::uint64_t v) { return v; }
static std::uint64_t fold(std::int64_t v) { return static_cast<std::uint64_t>(v); }
static std::uint64_t fold(const Reading& r) {
    std::uint32_t bits;
    std::memcpy(&bits, &r.value, 4);
    return static_cast<std::uint64_t>(r.ts) + r.sensor + bits + r.status;
}

static void print(const char* kind, const std::string& d, const std::string& p, const std::string& v, std::size_t n,
                  std::size_t mem, double ns, double hit, std::size_t cache) {
    std::printf("%s,%s,%s,%s,%zu,%zu,%.3f,%.5f,%zu\n", kind, d.c_str(), p.c_str(), v.c_str(), n, mem, ns, hit, cache);
}


// Stack patterns: a list of operations, each +1 (push the next value), -1 (pop), or
// 2 + depth (peek at that depth). Built from a start depth of n.
static std::vector<std::int64_t> stack_ops(const std::string& p, std::size_t n, std::size_t ops) {
    std::vector<std::int64_t> o;
    o.reserve(ops);
    std::size_t depth = n;
    auto push = [&] { o.push_back(1); ++depth; };
    auto pop = [&] { if (depth) { o.push_back(-1); --depth; } else push(); };
    if (p == "drain") {                       // pop everything, then push it back
        for (std::size_t k = 0; k < n; ++k) pop();
        for (std::size_t k = 0; k < n; ++k) push();
    } else if (p == "jitter") {               // up and down by a few around one depth
        while (o.size() < ops) { std::size_t k = 1 + next() % 8; for (std::size_t j = 0; j < k; ++j) push(); for (std::size_t j = 0; j < k; ++j) pop(); }
    } else if (p == "backtrack") {            // a search trail: push a run, then pop back to an earlier level
        while (o.size() < ops) {
            std::size_t up = 1 + next() % 2000;
            for (std::size_t j = 0; j < up; ++j) push();
            std::size_t down = std::min<std::size_t>(depth, std::size_t(-std::log(1.0 - uni()) * 1500));
            for (std::size_t j = 0; j < down; ++j) pop();
        }
    } else if (p == "walk") {                 // a fair random walk of pushes and pops
        while (o.size() < ops) (next() & 1) ? push() : pop();
    } else if (p == "peek") {                 // 90% push/pop, 10% reads, depth exponential, mean 20000
        while (o.size() < ops) {
            unsigned r = next() % 10;
            if (r == 0) o.push_back(2 + std::int64_t(std::min<std::size_t>(depth - 1, std::size_t(-std::log(1.0 - uni()) * 20000))));
            else (next() & 1) ? push() : pop();
        }
    } else if (p == "deeppeek") {             // 99% push/pop, 1% reads anywhere in the stack
        while (o.size() < ops) {
            if (next() % 100 == 0) o.push_back(2 + std::int64_t(next() % depth));
            else (next() & 1) ? push() : pop();
        }
    } else {
        std::fprintf(stderr, "unknown stack pattern %s\n", p.c_str());
        std::exit(2);
    }
    return o;
}

template <class T>
static void run_stack(const std::string& d, const std::string& p, const std::string& v, std::size_t n, std::vector<T> data) {
    std::vector<T> more(data.begin(), data.begin() + std::min<std::size_t>(n, 1 << 20));   // values to push
    auto ops = stack_ops(p, n, 20'000'000);
    std::uint64_t acc = 0;
    auto time = [&](auto&& push, auto&& pop, auto&& peek) {
        std::size_t m = 0;
        auto t0 = Clock::now();
        for (std::int64_t op : ops) {
            if (op == 1) push(more[m++ & (more.size() - 1)]);
            else if (op == -1) acc += fold(pop());
            else acc += fold(peek(std::size_t(op - 2)));
        }
        return std::chrono::duration<double, std::nano>(Clock::now() - t0).count() / double(ops.size());
    };
    if (v == "growbuf") {
        GrowBuf<T> b;
        for (const T& x : data) b.push(x);
        std::vector<T>().swap(data);
        double ns = time([&](const T& x) { b.push(x); },
                         [&] { T x = b[b.size() - 1]; b.truncate(b.size() - 1); return x; },
                         [&](std::size_t dd) -> const T& { return b[b.size() - 1 - dd]; });
        print("stack", d, p, v, n, n * sizeof(T), ns, 1.0, 0);
    } else if (v == "stack") {                // topstack::Stack: alloc to push, free_top to pop
        auto [st, err] = Stack::create();
        if (!st) {
            std::fprintf(stderr, "Stack::create failed\n");
            std::exit(2);
        }
        T* first = nullptr;
        T* top = nullptr;   // one past the top element
        for (const T& x : data) {
            T* q = new (st->alloc(sizeof(T), alignof(T))) T(x);
            if (!first) first = q;
            top = q + 1;
        }
        std::vector<T>().swap(data);
        double ns = time([&](const T& x) { top = new (st->alloc(sizeof(T), alignof(T))) T(x) + 1; },
                         [&] { --top; T x = *top; st->free_top(top, sizeof(T)); return x; },
                         [&](std::size_t dd) -> const T& { return top[-1 - std::ptrdiff_t(dd)]; });
        (void)first;
        print("stack", d, p, v, n, n * sizeof(T), ns, 1.0, 0);
    } else if (v == "raw") {                  // lower bound: a plain array and a pointer
        std::vector<T> arr(n + 4 * (std::size_t(1) << 20));
        std::copy(data.begin(), data.end(), arr.begin());
        T* top = arr.data() + n;
        std::vector<T>().swap(data);
        double ns = time([&](const T& x) { *top++ = x; },
                         [&] { return *--top; },
                         [&](std::size_t dd) -> const T& { return top[-1 - std::ptrdiff_t(dd)]; });
        print("stack", d, p, v, n, n * sizeof(T), ns, 1.0, 0);
    } else if (v == "cstack" || v == "cstackpin") {
        CompactStack<T> s;
        for (const T& x : data) s.push(x);
        if (v == "cstackpin") {          // a few long-lived pins deep down, one held as a pointer
            T* p0 = s.pin(10);
            (void)s.pin(s.size() / 3);
            (void)s.pin(s.size() / 2);
            acc += static_cast<std::uint64_t>(reinterpret_cast<std::uintptr_t>(p0) & 1);
        }
        std::vector<T>().swap(data);
        s.reset_stats();
        std::size_t mem0 = s.memory_bytes();
        double ns = time([&](const T& x) { s.push(x); }, [&] { return s.pop(); },
                         [&](std::size_t dd) -> const T& { return s.peek(dd); });
        auto st = s.stats();
        // memory at n elements, plus what the cache grew by during the operations
        print("stack", d, p, v, n, mem0 + (st.bytes - 65536), ns, st.hit_rate(), st.bytes);
    } else if (v == "untyped") {
        CompactStack<> s;
        for (const T& x : data) s.push<T>(x);
        std::vector<T>().swap(data);
        s.reset_stats();
        std::size_t mem0 = s.memory_bytes();
        double ns = time([&](const T& x) { s.push<T>(x); }, [&] { return s.pop<T>(); },
                         [&](std::size_t dd) { return s.peek<T>(dd); });
        auto st = s.stats();
        print("stack", d, p, v, n, mem0 + (st.bytes > 0 ? 0 : 0), ns, st.reads ? 1.0 - double(st.misses) / double(st.reads) : 1.0, st.bytes);
    } else {
        std::fprintf(stderr, "unknown variant %s\n", v.c_str());
        std::exit(2);
    }
    sink = acc;
}

// Mixed records: record k is a Reading (k % 3 == 0), an array of 1 + (k / 3) % 7 ids
// (k % 3 == 1) or a u32 (k % 3 == 2). Push makes the next record, pop drops the top one,
// peek reads the first 8 bytes of a record.
static void run_mixed(const std::string& p, const std::string& v, std::size_t n) {
    auto rd = readings(1 << 20);
    auto ids = sorted_ids(1 << 22);
    auto ops = stack_ops(p, n, 20'000'000);
    std::uint64_t acc = 0;
    std::size_t ri = 0, ii = 0;
    auto kind = [](std::size_t k) { return k % 3; };
    auto count = [](std::size_t k) { return 1 + (k / 3) % 7; };
    std::uint32_t u = 7;
    if (v == "stack") {                       // Stack, with the program knowing each record's place
        auto [st, err] = Stack::create();
        if (!st) std::exit(2);
        std::vector<unsigned char*> at;       // where each record starts (a program would know this)
        at.reserve(n + 4 * (std::size_t(1) << 20));
        auto push = [&] {
            std::size_t k = at.size();
            unsigned char* q;
            if (kind(k) == 0) q = reinterpret_cast<unsigned char*>(new (st->alloc(sizeof(Reading), alignof(Reading))) Reading(rd[ri++ & ((1 << 20) - 1)]));
            else if (kind(k) == 1) {
                std::size_t c = count(k);
                auto* a = static_cast<std::uint64_t*>(st->alloc(c * 8, 8));
                std::memcpy(a, &ids[ii & ((1 << 22) - 1) & ~std::size_t(7)], c * 8);
                ii += c;
                q = reinterpret_cast<unsigned char*>(a);
            } else q = reinterpret_cast<unsigned char*>(new (st->alloc(4, 4)) std::uint32_t(u += 3));
            at.push_back(q);
        };
        auto size_of = [&](std::size_t k) { return kind(k) == 0 ? sizeof(Reading) : kind(k) == 1 ? count(k) * 8 : 4; };
        for (std::size_t k = 0; k < n; ++k) push();
        std::size_t mem = st->used();
        std::size_t m = 0;
        auto t0 = Clock::now();
        for (std::int64_t op : ops) {
            if (op == 1) push();
            else if (op == -1) {
                std::size_t k = at.size() - 1;
                std::uint64_t x;
                std::memcpy(&x, at[k], kind(k) == 2 ? 4 : 8);
                acc += x;
                st->free_top(at[k], size_of(k));
                at.pop_back();
            } else {
                std::size_t k = at.size() - 1 - std::size_t(op - 2);
                std::uint64_t x = 0;
                std::memcpy(&x, at[k], kind(k) == 2 ? 4 : 8);
                acc += x;
            }
            ++m;
        }
        double ns = std::chrono::duration<double, std::nano>(Clock::now() - t0).count() / double(ops.size());
        print("stack", "mixed", p, v, n, mem + at.size() * 0, ns, 1.0, 0);
    } else if (v == "untyped") {
        CompactStack<> s;
        std::size_t k = 0;
        auto push = [&] {
            if (kind(k) == 0) (void)s.make<Reading>(rd[ri++ & ((1 << 20) - 1)]);
            else if (kind(k) == 1) {
                std::size_t c = count(k);
                (void)s.make_array<std::uint64_t>(c, &ids[ii & ((1 << 22) - 1) & ~std::size_t(7)]);
                ii += c;
            } else (void)s.make<std::uint32_t>(u += 3);
            ++k;
        };
        for (std::size_t j = 0; j < n; ++j) push();
        s.reset_stats();
        std::size_t mem0 = s.memory_bytes();
        std::size_t used0 = s.used();
        auto t0 = Clock::now();
        for (std::int64_t op : ops) {
            if (op == 1) push();
            else if (op == -1) {
                --k;
                acc += kind(k) == 2 ? s.pop<std::uint32_t>() : s.pop<std::uint64_t>();
            } else {
                std::size_t kk = k - 1 - std::size_t(op - 2);
                acc += kind(kk) == 2 ? s.peek<std::uint32_t>(std::size_t(op - 2)) : s.peek<std::uint64_t>(std::size_t(op - 2));
            }
        }
        double ns = std::chrono::duration<double, std::nano>(Clock::now() - t0).count() / double(ops.size());
        auto st = s.stats();
        (void)used0;
        print("stack", "mixed", p, v, n, mem0, ns, st.reads ? 1.0 - double(st.misses) / double(st.reads) : 1.0, st.bytes);
    } else {
        std::fprintf(stderr, "mixed: stack or untyped\n");
        std::exit(2);
    }
    sink = acc;
}

int main(int argc, char** argv) {
    if (argc < 4) {
        std::fprintf(stderr, "usage: %s <ids|times|structs> <pattern> <variant> [elements]\n", argv[0]);
        return 2;
    }
    std::string d = argv[1], p = argv[2], v = argv[3];
    std::size_t n = argc > 4 ? std::strtoull(argv[4], nullptr, 10) : (std::size_t(16) << 20);
    if (d == "ids") run_stack(d, p, v, n, sorted_ids(n));
    else if (d == "times") run_stack(d, p, v, n, timestamps(n));
    else if (d == "structs") run_stack(d, p, v, n, readings(n));
    else if (d == "mixed") run_mixed(p, v, n);
    else { std::fprintf(stderr, "unknown data %s\n", d.c_str()); return 2; }
}
