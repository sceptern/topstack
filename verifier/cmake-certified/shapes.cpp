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
// Division and remainder: by a literal other than 0 and -1, or by a variable after the
// check `if (b <= 0) return;`, which rules out both division by zero and INT_MIN / -1.
void averages(int n, int parts) {
    topstack::GrowBuf<int> buckets;
    for (int i = 0; i < n; ++i) {
        if (!buckets.push(i * 7 % 10)) return;
    }
    int sum = 0;
    for (int i = 0; i < n; ++i) {
        if (i < buckets.size()) {
            sum = sum + buckets[i];
        }
    }
    int half = sum / 2;
    int odd = sum % 2;
    int per = 0;
    if (parts <= 0) return;
    per = sum / parts;
    int rest = 0;
    if (parts <= 0) return;
    rest = sum % parts;
    int idx = per / -3;
    if (idx >= 0 && idx < buckets.size()) {
        buckets[idx] = half + odd + rest;
    }
}
// Helpers that return int, char, a pointer, or nothing.
struct Cell {
    int v = 0;
    char c = 'a';
};

static int clamp(int x, int lo, int hi) {
    int r = x;
    if (r < lo) {
        r = lo;
    }
    if (r > hi) {
        r = hi;
    }
    return r;
}

static char grade(int score) {
    char g = 'c';
    if (score > 50) {
        g = 'b';
    }
    if (score > 80) {
        g = 'a';
    }
    return g;
}

static Cell* find(topstack::GrowBuf<Cell>& cells, int n, int want) {
    Cell* hit = nullptr;
    for (int i = 0; i < n; ++i) {
        if (i < cells.size()) {
            Cell* at = &cells[i];
            if (at->v == want) {
                hit = at;
            }
        }
    }
    return hit;
}

static void bump(topstack::GrowBuf<Cell>& cells, int i) {
    if (i >= 0 && i < cells.size()) {
        int nv = clamp(cells[i].v + 1, 0, 100);
        cells[i].v = nv;
    }
}

void returns_demo(int n, int want) {
    topstack::GrowBuf<Cell> cells;
    for (int i = 0; i < n; ++i) {
        char g = grade(i * 10);
        if (!cells.push(Cell{i * 10, g})) return;
    }
    bump(cells, 2);
    Cell* c = find(cells, n, want);
    if (c != nullptr) {
        char g2 = grade(c->v);
        c->c = g2;
        int top = clamp(c->v, 0, 50);
    }
}
