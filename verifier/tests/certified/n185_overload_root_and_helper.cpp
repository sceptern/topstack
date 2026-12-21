#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

static int run(int n, int step) { return n * step; }

// V37: the overloads of a name are all roots or all helpers.
void run(int n) {
    topstack::GrowBuf<int> b;
    int v = run(n, 2);
    if (!b.push(v)) return;
    int t = 0;
    for (int x : b) t = t + x;
    std::cout << t << "\n";
}
