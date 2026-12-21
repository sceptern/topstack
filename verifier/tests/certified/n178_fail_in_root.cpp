#include <iostream>
#include <topstack/fail.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

static int run2(int n) { return n; }

// V36: a root has no catch_from above it, so fail there would stop the program.
void run(int n) {
    if (n < 0) topstack::fail(n);
    auto r = topstack::catch_from<int>(run2, n);
    int out = r.value;
    std::cout << out << "\n";
}
