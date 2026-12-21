#include <iostream>
#include <topstack/fail.hpp>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

namespace {
struct Counter {
    int n = 0;
    void add(int k) {
        if (k > 9) topstack::fail(k);
        n = n + k;
    }
};
}

// V36: fail stands only in free functions.
void run(int n) {
    Counter c;
    c.add(n);
    int out = c.n;
    std::cout << out << "\n";
}
