#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V34: fixed-size arrays as struct fields, used locally, through a reference and in methods.
struct Board {
    int cells[9] = {};
    long long weights[3] = {1, 2, 3};
    int moves = 0;
};

static bool place(Board& b, int at, int who) {
    if (at >= 0 && at < 9) {
        if (b.cells[at] == 0) {
            b.cells[at] = who;
            b.moves = b.moves + 1;
        }
    }
    return true;
}

static int filled(Board& b) {
    int n = 0;
    for (int c : b.cells) {
        if (c != 0) n = n + 1;
    }
    return n;
}

namespace {
struct Counter {
    int hits[4] = {};
    void add(int k) {
        if (k >= 0 && k < 4) hits[k] = hits[k] + 1;
    }
    int total() {
        int s = 0;
        for (int i = 0; i < 4; ++i) s = s + hits[i];
        return s;
    }
};
}

void run(int n) {
    topstack::GrowBuf<int> log;
    Board b;
    for (int i = 0; i < 9; ++i) {
        if (!place(b, (i * n) % 9, 1 + i % 2)) return;
    }
    int f = filled(b);
    long long w = b.weights[0] + b.weights[2];
    Counter c;
    for (int i = 0; i < 10; ++i) c.add(i % 5);
    int t = c.total();
    if (!log.push(f)) return;
    int m = b.moves;
    std::cout << f << " " << m << " " << w << " " << t << "\n";
}
