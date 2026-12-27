// V96: a refused function (it takes a std::vector) changes what the others rely on.   proved: / open: are what run_functions.py expects.
// proved: get_fixed Ring::Ring Ring::count
// open: set_n get same Ring::jump Ring::look Ring::now
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
static int n = 2;
static int fixed = 1;
static void set_n(std::vector<int>& v) { n = v[0]; }
static int get(int k) {
    topstack::GrowBuf<int> a;
    for (int i = 0; i < 5; i++) { if (!a.push(k)) std::abort(); }
    return a[n];                                 // n is not always 2
}
static int get_fixed(int k) {
    topstack::GrowBuf<int> a;
    for (int i = 0; i < 5; i++) { if (!a.push(k)) std::abort(); }
    return a[fixed];
}
namespace {
class Ring {
    topstack::GrowBuf<int> d;
    int at = 0;
    int seen = 0;
  public:
    Ring() { for (int i = 0; i < 8; i++) { if (!d.push(0)) std::abort(); } }
    void jump(std::vector<int>& v) { at = v[0]; }
    void look(std::vector<int>& v) { v[0] = seen; }
    int now() { return d[at]; }                  // jump can have put anything in `at`
    int count() { seen = seen + 1; return seen; }
};
}
static void same(topstack::GrowBuf<int>& a, topstack::GrowBuf<int>& b) {     // main hands it one buffer twice
    if (b.size() > 0) { a.truncate(0); int x = b[0]; std::printf("%d\n", x); }
}
int main() {
    std::vector<int> v(1);
    set_n(v); Ring r; r.jump(v); r.look(v);
    std::printf("%d %d %d %d\n", get(1), get_fixed(1), r.now(), r.count());
    topstack::GrowBuf<int> q;
    if (!q.push(1)) return 1;
    same(q, q);
    return 0;
}
