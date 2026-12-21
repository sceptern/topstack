#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V29: make (which can return null) is still refused in a void helper: the helper's
// `return;` on failure could not tell its caller.
static void bump(int& acc, int n) {
topstack::Scope s;
int* p = topstack::make<int>(n);
if (!p) return;
acc = acc + *p;
}

void run(int n) {
topstack::GrowBuf<int> b;
int acc = 0;
bump(acc, n);
if (!b.push(acc)) return;
std::printf("%d\n", acc);
}
