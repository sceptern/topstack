// V72: facts that loops do not touch hold after them: sizes, products and limits set up before three
// nested loops are still known inside the last. An int made from a double is in the range of int.
#include <cmath>
#include <math.h>
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

static void fill(topstack::GrowBuf<int>& g, int rows, int cols, int v) {
    for (int r = 0; r < rows; ++r) {
        for (int c = 0; c < cols; ++c) { g[r * cols + c] = v + c; }
    }
}
void frames(int n) {
    topstack::Scope sc;
    if (n < 2 || n > 50) return;
    int cols = 2 * n - 1;
    int cells = n * cols;
    topstack::GrowBuf<int> grid;
    for (int k = 0; k < cells; ++k) { if (!grid.push(0)) return; }
    topstack::GrowBuf<int> sums;
    for (int k = 0; k < n; ++k) { if (!sums.push(0)) return; }
    int steps = 0;
    double want = 3 * n * log((double)n);
    if (want >= 1.0 && want < 2147483648.0) { steps = (int)want; }
    int s = 0;
    while (s < steps) {
        int row = s % n;
        fill(grid, n, cols, s);
        for (int c = 0; c < cols; ++c) { sums[row] = sums[row] + grid[row * cols + c]; }
        s++;
    }
    int first = sums[0];
    int last = sums[n - 1];
    int corner = grid[cells - 1];
    std::printf("%d %d %d\n", first, last, corner);
}
int main() { frames(7); }
