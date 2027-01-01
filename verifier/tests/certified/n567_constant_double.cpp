// V105: nothing is known about the value of `4 * 2`, so an index taken from it needs a test
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
const double pi = 3.5;
const int N = 4 * 2;
static void rec(double a, int k, topstack::GrowBuf<double>& r) {
    if (k > 0) { rec(a + pi, k - 1, r); return; }
    if (!r.push(a)) std::abort();
    r[N] = pi;
}
void topstack_main(int n) { topstack::GrowBuf<double> b; rec(1.0, 2, b); std::printf("%d\n", static_cast<int>(b.size())); }
int main() { topstack_main(3); return 0; }
