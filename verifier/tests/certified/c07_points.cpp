#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// A buffer of plain structs, helpers taking it by reference, wrapping arithmetic,
// and a nullable pointer narrowed by a null test.
struct Pt {
    int x = 0;
    int y = 0;
    char tag = 'p';
};

static bool add_point(topstack::GrowBuf<Pt>& pts, int x, int y) {
    if (!pts.push(Pt{x, y, 'p'})) return false;
    return true;
}

static bool sum_x(topstack::GrowBuf<Pt>& pts, int& out) {
    int i = 0;
    out = 0;
    while (i < pts.size()) {
        out = out + pts[i].x;
        i = i + 1;
    }
    return true;
}

void points(int n) {
    topstack::GrowBuf<Pt> pts;
    for (int k = 0; k < n; k++) {
        if (!add_point(pts, k, k * k)) return;
    }
    int total = 0;
    if (!sum_x(pts, total)) return;
    Pt* best = nullptr;
    if (0 < pts.size()) {
        Pt* first = &pts[0];
        best = first;
    }
    if (best != nullptr) {
        best->y = total;
        int* yy = &best->y;
        *yy = *yy - 1;
    }
}
