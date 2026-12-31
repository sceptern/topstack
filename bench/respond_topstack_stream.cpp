// Goose's respond benchmark in its streaming form (bench/goose/respond_stream.goose,
// VARIANT 1 of the C++ version) with topstack: no response object. The JSON goes
// straight into one GrowBuf, cleared for each request. respond_topstack.cpp is the
// version that builds the typed response first.
#include "bench.h"
#include <topstack/grow_buf.hpp>

#include <charconv>
#include <cstdlib>
#include <cstring>

using topstack::GrowBuf;

static void put(GrowBuf<char>& out, const char* s, size_t n) {
    char* p = out.extend(n);
    if (!p) std::abort();
    std::memcpy(p, s, n);
}
template <size_t N> static void lit(GrowBuf<char>& out, const char (&s)[N]) { put(out, s, N - 1); }
static void ch(GrowBuf<char>& out, char c) { if (!out.push(c)) std::abort(); }

static uint64_t fnv(const char* s, size_t n) {
    uint64_t h = 0xcbf29ce484222325ull;
    for (size_t i = 0; i < n; i++) h = (h ^ (unsigned char)s[i]) * 0x100000001b3ull;
    return h;
}


static void emit_int(GrowBuf<char>& o, long long v) {
    char buf[24];
    std::to_chars_result res = std::to_chars(buf, buf + sizeof(buf), v);
    put(o, buf, (size_t)(res.ptr - buf));
}

static void emit_name(GrowBuf<char>& o, uint64_t seed) {
    uint64_t r = xs_next(seed);
    long long n = 3 + (long long)xs_mod(r, 8);
    bool odd = xs_mod(r >> 8, 8) == 0;
    ch(o, '"');
    for (long long i = 0; i < n; i++) {
        r = xs_next(r);
        if (odd && i == 1) {
            ch(o, '\\');
            ch(o, xs_mod(r, 2) == 0 ? '"' : '\\');
        } else {
            ch(o, (char)('a' + xs_mod(r, 26)));
        }
    }
    ch(o, '"');
}

static void emit_sku(GrowBuf<char>& o, uint64_t seed) {
    uint64_t r = xs_next(seed);
    ch(o, '"');
    ch(o, (char)('A' + xs_mod(r, 26)));
    ch(o, (char)('A' + xs_mod(r >> 8, 26)));
    for (int i = 0; i < 4; i++) { r = xs_next(r); ch(o, (char)('0' + xs_mod(r, 10))); }
    ch(o, '"');
}

// One request: rendered as it is generated, into the buffer of the last one.
static uint64_t handle(GrowBuf<char>& out, uint64_t seed, long long& len) {
    uint64_t r0 = xs_next(seed);
    long long n = 1 + (long long)xs_mod(r0, 8);
    out.clear();
    lit(out, "{\"id\":");
    emit_int(out, (long long)xs_mod(r0 >> 4, 1000000));
    lit(out, ",\"user\":");
    emit_name(out, r0 >> 8);
    lit(out, ",\"items\":[");
    long long total = 0;
    uint64_t r = r0 >> 16;
    for (long long i = 0; i < n; i++) {
        r = xs_next(r);
        if (i > 0) ch(out, ',');
        long long qty = 1 + (long long)xs_mod(r >> 8, 5);
        long long price = 100 + (long long)xs_mod(r >> 16, 99900);
        lit(out, "{\"sku\":");
        emit_sku(out, r);
        lit(out, ",\"qty\":");
        emit_int(out, qty);
        lit(out, ",\"price\":");
        emit_int(out, price);
        ch(out, '}');
        total += qty * price;
    }
    lit(out, "],\"total\":");
    emit_int(out, total);
    ch(out, '}');
    len = (long long)out.size();
    return fnv(out.data(), out.size());
}

int main() {
    GrowBuf<char> out;                     // one buffer for the whole run
    uint64_t seed = 12345, h = 0;
    long long bytes = 0;
    for (long long i = 0; i < BENCH_N; i++) {
        seed = xs_next(seed);
        long long l = 0;
        uint64_t hh = handle(out, seed, l);
        h = h ^ (hh * 31 + (uint64_t)i);
        bytes += l;
    }
    emit(BENCH_N);
    emit(bytes);
    emit_u(h);
    return 0;
}
