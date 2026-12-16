#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V12: direct recursion. A recursive function takes values, references and buffers,
// passes its references and buffers on unchanged, holds no pointers and opens no owner
// around its own call.

// Sum of a binary tree stored in a buffer: the children of i are 2i+1 and 2i+2.
static long long tree_sum(topstack::GrowBuf<int>& t, int i) {
    long long s = 0;
    if (i >= 0 && i < t.size()) {
        s = t[i];
        if (i < 1000000) {
            long long l = tree_sum(t, 2 * i + 1);
            long long r = tree_sum(t, 2 * i + 2);
            s = s + l + r;
        }
    }
    return s;
}

static std::uint64_t fib(int n) {
    std::uint64_t r = 0;
    if (n < 2) {
        if (n > 0) r = 1;
    } else {
        std::uint64_t a = fib(n - 1);
        std::uint64_t b = fib(n - 2);
        r = a + b;
    }
    return r;
}

static bool fill(topstack::GrowBuf<int>& b, int n) {
    if (n > 0) {
        if (!b.push(n)) return false;
        if (!fill(b, n - 1)) return false;
    }
    return true;
}

static void count_down(int& total, int n) {
    if (n > 0) {
        total = total + n;
        count_down(total, n - 1);
    }
}

void run(int n) {
    topstack::GrowBuf<int> tree;
    if (!fill(tree, n)) return;
    long long s = tree_sum(tree, 0);
    std::uint64_t f = fib(n % 20);
    int total = 0;
    count_down(total, n % 100);
    std::cout << s << " " << f << " " << total << "\n";
}
