#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V29: a local object still may not live across a recursive call.
namespace {
struct Q {
int v = 0;
};
}

static bool walk(int& acc, int n) {
if (n <= 0) return true;
if (n > 0) {
Q q;
q.v = n;
if (!walk(acc, n - 1)) return false;
acc = acc + q.v;
}
return true;
}

void run(int n) {
topstack::GrowBuf<int> buf;
int t = 0;
int m = n % 9;
if (m < 0) {
m = 0 - m;
}
if (!walk(t, m)) return;
if (!buf.push(t)) return;
std::printf("%d\n", t);
}
