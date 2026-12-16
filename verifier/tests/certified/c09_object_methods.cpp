#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// An object with a constructor, a destructor and methods. The destructor runs at the end
// of the block and on every early return out of it; the mirror runs it in both places.
namespace {
struct Tally {
    int total = 0;
    int calls = 0;
    topstack::GrowBuf<int> seen;
    Tally(int start) {
        total = start;
    }
    ~Tally() {
        calls = 0;
        seen.clear();
    }
    bool add(int v) {
        if (!seen.push(v)) return false;
        if (__builtin_add_overflow(total, v, &total)) return false;
        calls = calls + 1;
        return true;
    }
    int last() {
        int r = -1;
        int n = calls - 1;
        if (n >= 0 && n < seen.size()) {
            r = seen[n];
        }
        return r;
    }
    void reset() {
        total = 0;
    }
};
}

void tally_demo(int n, int start) {
    Tally t(start);
    for (int k = 0; k < n; ++k) {
        if (!t.add(k)) return;
        if (t.calls > 5) {
            t.reset();
        }
    }
    int got = t.last();
    if (got < 0) {
        return;
    }
}
