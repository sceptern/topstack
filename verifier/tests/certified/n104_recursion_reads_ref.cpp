// A call of the function's own group inside an expression that also reads one of its
// references: C++ may read `seen` before or after the call changes it.
static int walk(int n, int& seen) {
    if (n <= 0) return 0;
    seen = seen + 1;
    return walk(n - 1, seen) + seen;
}

#include <topstack/grow_buf.hpp>
void run(int n) {
    topstack::GrowBuf<int> b;
    int seen = 0;
    int k = n % 10;
    if (k < 0) return;
    int r = walk(k, seen);
    if (!b.push(r)) return;
}
