// V70: std::sqrt, exp, pow, abs, log on float and double.
#include <cmath>
#include <cstdio>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
static double sq(double x) { double r = std::sqrt(x) + std::pow(x, 2.0); return r; }
void root(int n) {
    topstack::Scope sc;
    topstack::GrowBuf<float> b;
    if (!b.push(2.0f)) return;
    float x = b[0];
    double r = sq(static_cast<double>(x));
    float y = std::exp(x) * std::sqrt(x);
    if (std::abs(r - 1.0) >= std::log(r)) { y = y + 1.0f; }
    double yd = y;
    std::printf("%f %f\n", r, yd);
}
int main() { root(1); }
