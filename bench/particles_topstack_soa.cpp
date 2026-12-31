// Goose's particles benchmark as a structure of arrays (VARIANT 1 of the C++ version)
// with topstack: six GrowBufs, each on a stack of its own, which compilers can update
// several particles at a time. particles_topstack.cpp is the array-of-structs version.
#include "bench.h"
#include <topstack/grow_buf.hpp>

#include <cstdlib>

using topstack::GrowBuf;

static const int STEPS = 200;

// One step. Different buffers never overlap, which __restrict tells the compiler.
static void step(float* __restrict px, float* __restrict py, float* __restrict pz, const float* __restrict vx,
                 float* __restrict vy, const float* __restrict vz, long long n) {
    for (long long i = 0; i < n; i++) {
        vy[i] += -0.0625f;
        px[i] += vx[i];
        py[i] += vy[i];
        pz[i] += vz[i];
        if (py[i] < 0.0f) { py[i] = -py[i]; vy[i] = -(vy[i] * 0.5f); }
    }
}

int main() {
    const long long n = BENCH_N;
    GrowBuf<float> buf[6];
    float* a[6];
    for (int k = 0; k < 6; k++)
        if (!(a[k] = buf[k].extend((size_t)n))) std::abort();
    float *px = a[0], *py = a[1], *pz = a[2], *vx = a[3], *vy = a[4], *vz = a[5];
    uint64_t r = 12345;
    for (long long i = 0; i < n; i++) {
        r = xs_next(r);
        px[i] = (float)xs_mod(r, 1024);
        py[i] = (float)xs_mod(r >> 12, 1024);
        pz[i] = (float)xs_mod(r >> 24, 1024);
        vx[i] = (float)((double)((long long)xs_mod(r >> 36, 256) - 128) / 16.0);
        vy[i] = (float)((double)((long long)xs_mod(r >> 44, 256) - 128) / 16.0);
        vz[i] = (float)((double)((long long)xs_mod(r >> 52, 256) - 128) / 16.0);
    }
    for (int s = 0; s < STEPS; s++) step(px, py, pz, vx, vy, vz, n);
    long long total = 0;
    for (long long i = 0; i < n; i++)
        total += (long long)(px[i] * 16.0f) + (long long)(py[i] * 16.0f) + (long long)(pz[i] * 16.0f);
    emit(n);
    emit(total);
    return 0;
}
