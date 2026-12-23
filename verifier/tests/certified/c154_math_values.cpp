// V70: what the model computes for math functions is what the program computes (model_runs.json).
#include <cmath>
#include <cstdio>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
static double mix(double x) { double r = std::sqrt(x) * 100.0 + std::pow(x, 3.0) + std::fmod(x, 1.5); return r; }
void root(int n) {
    topstack::Scope sc;
    topstack::GrowBuf<double> b;
    double x = static_cast<double>(n) + 0.25;
    if (!b.push(mix(x))) return;
    double y = b[0] - std::exp(std::log(x)) + std::atan2(x, 2.0);
    float f = std::sqrt(2.0f) * 10.0f;
    int k = 0;
    if (y >= 0.0 && y < 1000000.0) { k = static_cast<int>(y); }
    int m = 0;
    if (f >= 0.0f && f < 100.0f) { m = static_cast<int>(f); }
}
