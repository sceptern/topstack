#include <iostream>
#include <topstack/fail.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

static int digit(int c) {
    if (c > 9) topstack::fail(c);
    return c;
}

// V36: a function that may fail is called only from catch_from or from another such function.
void run(int n) {
    auto r = topstack::catch_from<int>(digit, n);
    int d = digit(n);
    int out = r.value + d;
    std::cout << out << "\n";
}
