// V96: a helper is safe where the proved function calls it, but a refused one calls it too, with anything.
// proved: small sum
// open: at uses_at bad_call Box::peek Box::raw Box::Box Box::never
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
static int at(topstack::GrowBuf<int>& b, int i) { return b[i]; }
static int uses_at(int k) {
    topstack::GrowBuf<int> b;
    if (!b.push(k)) std::abort();
    int x = at(b, 0);
    return x;
}
static int bad_call(topstack::GrowBuf<int>& b, std::vector<int>& v) { return at(b, v[0]); }
static int small(int a, int b) { if (b > 0) { return a / b; } return 0; }
static int sum(topstack::GrowBuf<int>& b) {
    int s = 0;
    int n = static_cast<int>(b.size());
    for (int i = 0; i < n; i++) { s = s + b[i]; }
    return s;
}
namespace {
class Box {
    topstack::GrowBuf<int> d;
    int peek(int i) { return d[i]; }             // private: only raw calls it, with anything
    int never() { return d[5]; }                 // nothing calls it
  public:
    Box() { if (!d.push(0)) std::abort(); }
    int raw(std::vector<int>& v) { return peek(v[0]); }
};
}
int main() {
    topstack::GrowBuf<int> b;
    if (!b.push(4)) return 1;
    std::vector<int> v(1); Box x;
    std::printf("%d %d %d %d %d\n", uses_at(1), bad_call(b, v), small(3, 1), sum(b), x.raw(v));
    return 0;
}
