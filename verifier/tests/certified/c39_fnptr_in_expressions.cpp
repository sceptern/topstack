#include <topstack/grow_buf.hpp>

template<typename T>
static T choose(T value) {
    return value;
}

static int identity(int input) {
    return input;
}

void combined_root(int input) {
    const auto fixed = &identity;
    auto add = [input](int delta) -> int { return input + delta; };
    topstack::GrowBuf<int> buf;
    if (!buf.push(choose<int>(fixed(add(1))))) return;
    int sum = 0;
    for (int value : buf) {
        sum += value;
    }
    if (!buf.push(sum)) return;
}
