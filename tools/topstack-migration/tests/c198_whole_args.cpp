// V105: a double given to an integer parameter or given back as one; main with objects and a call as its status.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
struct Ratio { long top = 0; unsigned long low = 1; };
static Ratio make(long a, unsigned long b) { Ratio r; r.top = a; r.low = b; return r; }
static int half(double x) { return x / 2; }
class Keep { std::vector<int> v; public: void add(int x) { v.push_back(x); } int total() const { int s = 0; for (int x : v) s += x; return s; } };
static long low(unsigned long x) { return x / 2; }
static unsigned wide(int x) { return x; }
int main() {
    Keep k;
    double d = 7.6;
    Ratio r = make(std::round(d), 1);
    k.add(half(9.5));
    k.add(static_cast<int>(r.top));
    std::printf("%ld %lu %d\n", r.top, r.low, k.total());
    std::size_t z = 9;
    Ratio q = make(z / 2, 3);
    std::printf("%ld %ld %u %lu\n", q.top, low(-4), wide(-1) % 7, q.low);
    std::fflush(stdout);
    return std::system("echo over");
}
