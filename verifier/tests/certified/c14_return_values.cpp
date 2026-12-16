#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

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
