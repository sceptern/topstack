// V105: true and false stored in numbers.
#include <cstdio>
#include <vector>
struct Mark { int seen = false; long hits = 0; };
static int next(int k) { return k + true; }
int main() {
    std::vector<unsigned> v(5, true);
    v[1] = false;
    v[2] = true;
    std::vector<bool> b(3, true);
    b[1] = false;
    Mark m;
    m.seen = true;
    int s = next(m.seen);
    for (unsigned x : v) s += x;
    for (bool x : b) if (x) s += 10;
    std::printf("%d\n", s);
}
