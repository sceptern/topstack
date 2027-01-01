// V105: constants the checker has no value for (a double, a float, `4 * 2`), used by a function that also takes a buffer
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
const double pi = 3.141592653589793;
const int N = 4 * 2;
static const unsigned M = 7u;
constexpr char C = 'x';
const bool B = true;
const float F = 0.5f;
static topstack::GrowBuf<double> ks;
static void rec(double a, int k, topstack::GrowBuf<double>& r) {
    if (k > N && B) { rec(a + F, k - 1, r); return; }
    if (!r.push(a * pi + M)) std::abort();
    if (ks.size() > 0) { double z = ks[0]; if (!r.push(z)) std::abort(); }
}
void topstack_main(int n) {
    ks.clear();
    if (!ks.push(pi)) std::abort();
    topstack::GrowBuf<double> b;
    rec(1.0, 9, b);
    if (C == 'x') { std::printf("%d\n", static_cast<int>(b.size())); }
}
int main() { topstack_main(3); return 0; }
