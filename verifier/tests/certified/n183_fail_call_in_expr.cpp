#include <iostream>
#include <topstack/fail.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

static int digit(int c) {
    if (c > 9) topstack::fail(c);
    return c;
}

static int twice(int c) {
    int v = 1 + digit(c);
    return v;
}

// V36: a call that may fail stands as a statement, so the return after it can be added.
void run(int n) {
    auto r = topstack::catch_from<int>(twice, n);
    int out = r.value;
    std::cout << out << "\n";
}
