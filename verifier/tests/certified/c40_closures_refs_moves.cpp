#include <topstack/grow_buf.hpp>
#include <cstdio>
#include <utility>

static auto make_adjuster(int start) {
    return [start](int increment) -> int { return start + increment; };
}

static int plus_one(int x) { return x + 1; }
static int minus_one(int x) { return x - 1; }

template<class T> static T identity(T x) { return x; }

static int count_down(int n) {
    if (n <= 0) return 0;
    return count_down(n - 1) + 1;
}

void extended_cpp(int input, bool upward) {
    auto owned = make_adjuster(input);
    auto reference = [&input](int delta) -> int { return input + delta; };
    const auto choose = upward ? &plus_one : &minus_one;
    upward = !upward;
    input = 10;
    int selected = choose(identity(owned(2) + reference(3)));
    int recursive = count_down(4);
    std::printf("%d %d\n", selected, recursive);
    topstack::GrowBuf<int> output;
    if (!output.push(selected)) return;
}

void move_cpp(int input) {
    topstack::GrowBuf<int> initial;
    if (!initial.push(input)) return;
    topstack::GrowBuf<int> final(std::move(initial));
    int result = 0;
    if (0 < final.size()) {
        result = final[0] + 3;
    }
    std::printf("%d\n", result);
}

void iterator_cpp(unsigned int input) {
    topstack::GrowBuf<unsigned int> numbers;
    if (!numbers.push(input)) return;
    unsigned int result = 0u;
    for (auto number : numbers) {
        result = result + number;
    }
    std::printf("%u\n", result);
}
