#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/slot_pool.hpp>
#include <topstack/stack.hpp>

// V29: a recursive function may hold a local object, a SlotPool and its slots in a block
// that makes no recursive call: they are gone before the call, like the block's pointers.
namespace {
struct Q {
int v = 0;
int w = 0;
~Q() {
w = v;
}
};
}

static bool walk(int& acc, int n) {
if (n <= 0) return true;
if (n % 2 == 0) {
Q q;
q.v = n;
acc = acc + q.v;
}
if (n > 0) {
topstack::SlotPool<int> sp;
int* e = sp.make(n);
if (!e) return false;
acc = acc + *e;
sp.free(e);
}
if (!walk(acc, n - 1)) return false;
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
