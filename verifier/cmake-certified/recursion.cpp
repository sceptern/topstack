#include <cstdint>
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V12: direct recursion. A recursive function takes values, references and GrowBuf
// references, passes its references and buffers on unchanged, holds no pointers or local
// objects, and has no Scope, Scratch or GrowBuf of its own open around its own call.
// Files with recursion are built with -fstack-clash-protection: running out of native
// stack stops the program at the guard page.

// Depth-first sum of a binary tree stored in a buffer (children of i: 2i+1 and 2i+2).
static long long subtree(topstack::GrowBuf<int>& t, int i) {
    long long s = 0;
    if (i >= 0 && i < t.size()) {
        s = t[i];
        if (i < 1000000) {
            long long l = subtree(t, 2 * i + 1);
            long long r = subtree(t, 2 * i + 2);
            s = s + l + r;
        }
    }
    return s;
}

// Euclid's algorithm, recursively, in unsigned arithmetic. The result goes out through a
// reference that every activation passes on.
static bool gcd(std::uint64_t& out, std::uint64_t a, std::uint64_t b) {
    if (b > 0) {
        std::uint64_t m = 0;
        if (b <= 0) return false;
        m = a % b;
        if (!gcd(out, b, m)) return false;
    } else {
        out = a;
    }
    return true;
}

// Collatz steps, pushing the path; a failed push is reported up the chain.
static bool collatz(topstack::GrowBuf<long long>& path, long long x, int left) {
    if (x > 1 && left > 0) {
        if (!path.push(x)) return false;
        long long next = x / 2;
        if (x % 2 != 0) {
            next = 3 * x + 1;
        }
        if (!collatz(path, next, left - 1)) return false;
    }
    return true;
}

void recursion_demo(int n) {
    topstack::GrowBuf<int> tree;
    for (int i = 0; i < n; i++) {
        if (!tree.push(i + 1)) return;
    }
    long long sum = subtree(tree, 0);
    std::uint64_t g = 0;
    if (!gcd(g, 1071ull, 462ull)) return;
    topstack::GrowBuf<long long> path;
    if (!collatz(path, 27, 200)) return;
    std::size_t steps = path.size();
    std::printf("recursion_demo: tree sum %lld, gcd %llu, collatz(27) %zu steps\n", sum, static_cast<unsigned long long>(g), steps);
}
