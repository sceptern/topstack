#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V29 (a mutant test): a pointer into the caller's buffer, held across a recursive call
// that pushes into that buffer (which may move it), is refused.
static bool walk(topstack::GrowBuf<int>& b, int& acc, int n) {
if (n <= 0) return true;
if (!b.push(n)) return false;
if (b.size() > 0) {
int* q = &b[0];
if (!walk(b, acc, n - 1)) return false;
acc = acc + *q;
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
if (!walk(buf, t, m)) return;
if (!buf.push(t)) return;
std::printf("%d\n", t);
}
