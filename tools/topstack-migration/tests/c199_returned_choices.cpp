// V105: one of two structs given back; a block in a block with a continue.
#include <cstdio>
#include <vector>
struct R { long a = 0; long b = 1; };
static R neg(const R& r) { return R{-r.a, r.b}; }
static R mk(long a, long b, bool n) { R r{a, b}; return n ? neg(r) : r; }
static R pick(const std::vector<R>& v, int k) { if (k >= 0 && k < static_cast<int>(v.size())) return v[k].a > 2 ? v[k] : mk(9, 9, k > 0); return R{}; }
int main() {
    std::vector<R> v;
    for (int i = 0; i < 6; i++) v.push_back(mk(i, 2 * i, i % 2 == 0));
    R r = pick(v, 3), q = pick(v, 1);
    int s = 0, i = 0;
    while (i < 5) { if (i == 2) { { ++i; continue; } } s += i; ++i; }
    std::printf("%ld %ld %ld %ld %d\n", r.a, r.b, q.a, q.b, s);
}
