#include <cstdint>
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

struct Pixel {
    std::uint8_t r = 0;
    std::uint8_t g = 0;
    std::uint8_t b = 0;
    std::int16_t depth = -1;
};

static std::uint8_t clamp8(int v) {
    if (v < 0) return 0;
    if (v > 255) return 255;
    return static_cast<std::uint8_t>(v);
}

static int luma(std::uint8_t r, std::uint8_t g, std::uint8_t b) {
    int y = 2 * r + 5 * g + b;
    return y / 8;
}

static short wrap_add(short a, short b) {
    return static_cast<short>(a + b);
}

void small_demo(int n) {
    topstack::GrowBuf<Pixel> img;
    for (int i = 0; i < n; i++) {
        if (!img.push(Pixel{clamp8(i * 3), clamp8(200 - i), static_cast<std::uint8_t>(i), static_cast<std::int16_t>(i - 50)})) return;
    }
    topstack::GrowBuf<std::int8_t> deltas;
    int total = 0;
    short acc = 0;
    for (int i = 0; i < n; i++) {
        if (!(i < img.size())) break;
        int y = luma(img[i].r, img[i].g, img[i].b);
        total = total + y;
        acc = wrap_add(acc, img[i].depth);
        signed char d = static_cast<signed char>(y - 64);
        if (!deltas.push(d)) return;
    }
    unsigned short u = 65535;
    std::uint32_t wide = u;
    long long big = acc;
    std::printf("small_demo: total %d acc %d wide %u big %lld\n", total, static_cast<int>(acc), wide, big);
}
