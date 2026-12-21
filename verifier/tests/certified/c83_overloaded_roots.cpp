#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V37: overloaded roots; C++ callers outside the certified code pick one by its arguments.
void run(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; ++i) {
        if (!b.push(i)) return;
    }
    int t = 0;
    for (int x : b) t = t + x;
    std::cout << t << "\n";
}

void run(int n, int step) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; ++i) {
        int v = i * step;
        if (!b.push(v)) return;
    }
    int t = 0;
    for (int x : b) t = t + x;
    std::cout << t << "\n";
}
