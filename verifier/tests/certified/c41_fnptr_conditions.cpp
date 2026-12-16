#include <topstack/grow_buf.hpp>
#include <cstdio>

static int clipped(int input) {
    if (input < 0) return 0;
    return input;
}

static bool small(int value) {
    return value < 4;
}

void pointer_root(int input) {
    const auto apply = &clipped;
    auto const accept = &small;
    topstack::GrowBuf<int> buffer;
    int value = apply(input);
    if (accept(value)) {
        if (!buffer.push(apply(value + 2))) return;
    }
    int result = 0;
    if (0 < buffer.size()) result = buffer[0];
    std::printf("%d\n", result);
}
