#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// Structs inside structs: in a GrowBuf, through pointers, and as local variables.
struct Point {
    int x = 0;
    int y = 0;
};

struct Segment {
    Point from;
    Point to;
    char tag = 'a';
};

static int length2(Segment& s) {
    int dx = s.to.x - s.from.x;
    int dy = s.to.y - s.from.y;
    return dx * dx + dy * dy;
}

void segments(int n) {
    topstack::GrowBuf<Segment> segs;
    for (int i = 0; i < n; ++i) {
        if (!segs.push(Segment{Point{i, 0}, Point{0, i}, 'b'})) return;
    }
    if (n > 0 && n - 1 < segs.size()) {
        Segment* last = &segs[n - 1];
        last->to.x = last->from.x + 3;
        Point* end = &last->to;
        end->y = 4;
        int* ex = &segs[0].from.x;
        *ex = 7;
    }
    Segment local;
    local.to.x = 3;
    local.to.y = 4;
    int d = length2(local);
}
