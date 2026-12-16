#include <topstack/grow_buf.hpp>
#include <cstdio>

static int total = 0;

namespace {
struct Stats {
    int count = 0;
    int last = 0;
    topstack::GrowBuf<int> seen;
    bool note(int v) {
        if (!seen.push(v)) return false;
        count = count + 1;
        last = v;
        total = total + 1;
        return true;
    }
};
}

static topstack::GrowBuf<int> history;
static Stats stats;

static bool record(int v) {
    if (!history.push(v)) return false;
    return true;
}

void feed(int n) {
    for (int i = 0; i < n; i++) {
        if (!record(i * 3)) return;
        if (!stats.note(i)) return;
    }
    int s = 0;
    for (int i = 0; i < n; i++) {
        if (i < history.size()) {
            s = s + history[i];
        }
    }
    if (stats.count > 0 && stats.count - 1 < stats.seen.size()) {
        s = s + stats.seen[stats.count - 1];
    }
    int t = total;
    int l = stats.last;
    std::printf("%d %d %d\n", s, t, l);
}
