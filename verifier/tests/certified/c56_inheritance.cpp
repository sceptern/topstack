#include <topstack/grow_buf.hpp>

// V26: single, non-virtual inheritance. A derived struct has its base's fields first
// (C++'s d.x names the base's x), calls the base's methods on itself, and is passed
// where a reference to the base is expected.
namespace {
struct Counter {
    int count = 0;
    int limit = 100;
    Counter() {
        count = 0;
    }
    bool bump(int by) {
        if (count + by > limit) return false;
        count = count + by;
        return true;
    }
    int left() {
        return limit - count;
    }
};

struct Log : Counter {
    topstack::GrowBuf<int> items;
    int last = -1;
    bool add(int v) {
        if (!bump(1)) return false;
        if (!items.push(v)) return false;
        last = v;
        return true;
    }
};

struct TaggedLog : Log {
    int tag = 7;
    bool add_tagged(int v) {
        if (!add(v * tag)) return false;
        return true;
    }
};
}

static int remaining(Counter& c) {
    int r = c.left();
    return r;
}

static bool fill(Counter& c, int n) {
    for (int i = 0; i < n; i++) {
        if (!c.bump(2)) return false;
    }
    return true;
}

void run(int n) {
    TaggedLog log;
    for (int i = 0; i < n; i++) {
        if (!log.add_tagged(i)) return;
        if (!log.add(i + 1)) return;
    }
    if (!fill(log, 3)) return;
    int r = remaining(log);
    int c = log.count;
    int k = static_cast<int>(log.items.size()) - 1;
    int last = 0;
    if (k >= 0 && k < log.items.size()) last = log.items[k];
    log.count = c + r + last + log.last;
}
