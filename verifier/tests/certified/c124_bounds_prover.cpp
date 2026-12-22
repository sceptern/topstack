// V67: accesses and divisions with no test in front of them, shown safe by the bounds prover
#include <cstdio>
#include <topstack/grow_buf.hpp>
static bool filled(topstack::GrowBuf<int>& a, int n) {
    for (int i = 0; i < n; ++i) {
        if (!a.push((i * 7) % 11)) return false;
    }
    return true;
}
static void insertion_sort(topstack::GrowBuf<int>& a, int n) {
    int i = 1;
    while (i < n) {
        int x = a[i];
        int j = i - 1;
        while (j >= 0 && a[j] > x) {
            a[j + 1] = a[j];
            j--;
        }
        a[j + 1] = x;
        i++;
    }
}
static int find(topstack::GrowBuf<int>& a, int n, int x) {
    int lo = 0;
    int hi = n - 1;
    while (lo <= hi) {
        int mid = lo + (hi - lo) / 2;
        if (a[mid] == x) return mid;
        if (a[mid] < x) { lo = mid + 1; } else { hi = mid - 1; }
    }
    return -1;
}
static int gcd(int a, int b) {
    while (b >= 1) {
        int t = a % b;
        a = b;
        b = t;
    }
    return a;
}
void prover(int n) {
    if (n < 1 || n > 1000) return;
    topstack::GrowBuf<int> a;
    if (!filled(a, n)) return;
    insertion_sort(a, n);
    int last = a[n - 1];
    int at = find(a, n, last);
    int got = -1;
    if (at >= 0) { got = a[at]; }
    int cols = 2 * n - 1;
    topstack::GrowBuf<int> grid;
    int cells = n * cols;
    for (int k = 0; k < cells; ++k) {
        if (!grid.push(0)) return;
    }
    int r = 0;
    while (r < n) {
        int c = 0;
        while (c < cols) {
            grid[r * cols + c] = r + c;
            c++;
        }
        r++;
    }
    int corner = grid[(n - 1) * cols + cols - 1];
    int g = gcd(48, 36);
    std::printf("%d %d %d %d\n", last, got, corner, g);
}
int main() { prover(9); }
