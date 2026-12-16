#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V21: methods may call each other on this, as free functions may, with the same rules: the
// members of a group return the same kind of value (here void and int).
namespace {
struct Walker {
    topstack::GrowBuf<int> seen;
    int depth = 0;
    void down(int n) {
        if (n <= 0) return;
        depth = depth + 1;
        int r = up(n - 1);
        depth = depth + r;
    }
    int up(int n) {
        if (n <= 0) return 0;
        down(n - 1);
        return 1;
    }
};
}

void walk_demo(int n) {
    Walker w;
    w.down(n % 10);
    int d = w.depth;
    topstack::GrowBuf<int> b;
    if (!b.push(d)) return;
}
