// V96: a public field beside private ones, which a function outside the class changes; a plain struct.
// proved: poke Gate::Gate Gate::steps Pair::total use_pair
// open: Gate::here vec
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
namespace {
class Gate {
    topstack::GrowBuf<int> d;
    int n = 0;
  public:
    int at = 0;
    Gate() { if (!d.push(0)) std::abort(); }
    int here() { return d[at]; }                 // poke can have put anything in `at`
    int steps() { n = n + 1; return n; }
};
struct Pair { int a = 0; int b = 0; int total() { return a + b; } };
void poke(Gate& g, int k) { g.at = k; }
int use_pair(Pair& p) { if (p.b > 0) { return p.a / p.b; } return 0; }
int vec(std::vector<int>& v) { return v[0]; }
}
int main() {
    Gate g; poke(g, 3); Pair p; std::vector<int> v(1);
    std::printf("%d %d %d %d %d\n", g.here(), g.steps(), p.total(), use_pair(p), vec(v));
    return 0;
}
