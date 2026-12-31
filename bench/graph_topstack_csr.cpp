// Goose's graph benchmark in its CSR form (bench/goose/graph_csr.goose, VARIANT 1 of
// the C++ version) with topstack: count each vertex's edges, then fill one flat array.
// Five arrays, each a GrowBuf on a stack of its own, made at their exact size in one
// step. graph_topstack.cpp is the version that links edges as they arrive.
#include "bench.h"
#include <topstack/grow_buf.hpp>

#include <algorithm>
#include <cstdlib>

using topstack::GrowBuf;

static const long long DEG = 8;
static const int SOURCES = 4;

// n elements at the end of an empty buffer, not set to anything yet.
static int32_t* array_of(GrowBuf<int32_t>& buf, long long n) {
    int32_t* p = buf.extend((size_t)n);
    if (!p) std::abort();
    return p;
}

int main() {
    const long long nv = BENCH_N, ne = nv * DEG;
    GrowBuf<int32_t> out_buf, start_buf;
    int32_t* const out = array_of(out_buf, ne);
    int32_t* const start = array_of(start_buf, nv + 1);
    std::fill_n(start, nv + 1, 0);
    {
        GrowBuf<int32_t> src_buf, dst_buf, fill_buf;        // only needed while building
        int32_t* const src = array_of(src_buf, ne);
        int32_t* const dst = array_of(dst_buf, ne);
        uint64_t r = 12345;
        for (long long e = 0; e < ne; e++) {
            r = xs_next(r);
            src[e] = (int32_t)xs_mod(r, (uint64_t)nv);
            dst[e] = (int32_t)xs_mod(r >> 24, (uint64_t)nv);
        }
        for (long long e = 0; e < ne; e++) start[src[e] + 1]++;
        for (long long v = 0; v < nv; v++) start[v + 1] += start[v];
        int32_t* const fill = array_of(fill_buf, nv + 1);
        std::copy_n(start, nv + 1, fill);
        for (long long e = 0; e < ne; e++) out[fill[src[e]]++] = dst[e];
    }

    GrowBuf<int32_t> dist_buf, q_buf;
    int32_t* const dist = array_of(dist_buf, nv);
    int32_t* const q = array_of(q_buf, nv);                 // each vertex goes in at most once
    long long total = 0;
    uint64_t seed = 999;
    for (int s = 0; s < SOURCES; s++) {
        seed = xs_next(seed);
        const long long srcv = (long long)xs_mod(seed, (uint64_t)nv);
        std::fill_n(dist, nv, -1);
        dist[srcv] = 0;
        q[0] = (int32_t)srcv;
        long long qn = 1;
        for (long long qh = 0; qh < qn; qh++) {
            const int32_t u = q[qh], d = dist[u];
            total += d;
            for (int32_t k = start[u]; k < start[u + 1]; k++) {
                const int32_t w = out[k];
                if (dist[w] < 0) {
                    dist[w] = d + 1;
                    q[qn++] = w;
                }
            }
        }
    }
    emit(nv + ne);
    emit(total);
    return 0;
}
