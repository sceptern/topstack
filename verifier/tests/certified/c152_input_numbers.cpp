// V70: Ordinary code sets float, double and long long variables; what it read is tested before it is an index.
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
struct Opt { float s = 0.0f; double t = 0.0; int kind = 0; };
void root(int n) {
    if (n < 1 || n > 1000) return;
    topstack::Scope sc;
    topstack::GrowBuf<Opt> b;
    int i = 0;
    while (i < n) {
        float s = 0.0f;
        double t = 0.0;
        long long w = 0;
        int k = 0;
        {
            float a; double d; char c; long long u;
            if (std::scanf("%f %lf %c %lld", &a, &d, &c, &u) != 4) { std::exit(1); }
            s = a;
            t = d;
            w = u;
            k = c;
        }
        if (!b.push(Opt{s, t, k})) return;
        if (w >= 0 && w < b.size()) { b[w].kind = 3; }
        i++;
    }
}
int main() { root(2); }
