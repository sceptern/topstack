// V105: an index that is worked out from another element, and rows of one buffer: one level at a time, each in a variable
#include <iostream>
#include <cstdlib>
#include <cmath>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
static void place(topstack::GrowBuf<int>& a, topstack::GrowBuf<int>& c, topstack::GrowBuf<int>& out, int m) {
    int n = static_cast<int>(a.size());
    for (int i = 0; i < n; i++) { out[c[a[i] - m] - 1] = a[i]; c[a[i] - m]--; }
}
static int cell(topstack::GrowBuf<int>& g, int cols, int i, int j) {
    if (g[(i) * cols + (j)] > 3) return 1;
    return g[(i - 1) * cols + j];
}
void topstack_main() {
    topstack::Scope scope;
    topstack::GrowBuf<int> a; topstack::GrowBuf<int> c; topstack::GrowBuf<int> d;
    for (int i = 0; i < 6; i++) { if (!a.push(2)) std::abort(); if (!c.push(6)) std::abort(); if (!d.push(3)) std::abort(); }
    place(a, c, d, 1);
    int r = d[0]; int q = cell(a, 2, 1, 1);
    std::cout << r << " " << q << "\n";
}
int main() { topstack_main(); return 0; }
