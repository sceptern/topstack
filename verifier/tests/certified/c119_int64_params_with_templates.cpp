// A file with function templates whose ordinary functions take long and std::int64_t
// parameters: the canonical text spells them long long, which is the same 64-bit type
#include <cstdint>
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

template <class T>
static T twice(T x) { return x + x; }

static long add(long a, long b) { return a + b; }
static std::int64_t scale(std::int64_t v, std::int64_t k) { return twice(v) * k; }

void run(long n) {
    long t = twice(n);
    long s = add(n, t);
    std::int64_t w = scale(s, 3);
    topstack::GrowBuf<long> b;
    if (!b.push(w)) return;
    if (0 < b.size()) {
        long v = b[0];
        std::printf("%ld\n", v);
    }
}

int main() { run(3); }
