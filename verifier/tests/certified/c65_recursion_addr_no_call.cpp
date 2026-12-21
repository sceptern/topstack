#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V29 (a mutant test): the same pointer, used and dropped before the recursive call.
static bool walk(topstack::GrowBuf<int>& b, int& acc, int n) {
if (n <= 0) return true;
if (!b.push(n)) return false;
if (b.size() > 0) {
int* q = &b[0];
acc = acc + *q;
}
if (!walk(b, acc, n - 1)) return false;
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
