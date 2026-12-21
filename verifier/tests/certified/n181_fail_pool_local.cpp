#include <iostream>
#include <topstack/fail.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <topstack/slot_pool.hpp>

// V36: fail jumps over this frame with longjmp, which would skip the pool's destructor.
static int digit(int c) {
    topstack::SlotPool<int> pool;
    if (c > 9) topstack::fail(c);
    return c;
}

void run(int n) {
    auto r = topstack::catch_from<int>(digit, n);
    int out = r.value;
    std::cout << out << "\n";
}
