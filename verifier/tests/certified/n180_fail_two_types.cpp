#include <iostream>
#include <topstack/fail.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

static int digit(int c) {
    if (c > 9) topstack::fail(c);
    return c;
}

// V36: one error type per file, so the nearest catch_from is always the one fail reaches.
void run(int n) {
    auto r = topstack::catch_from<long long>(digit, n);
    int out = r.value;
    std::cout << out << "\n";
}
